from pymongo import AsyncMongoClient
from pymongo.errors import PyMongoError

from app.config.settings import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class MongoConnection:
    """Holds one async MongoDB client for the API process."""

    def __init__(self) -> None:
        self._client: AsyncMongoClient | None = None

    async def connect(self) -> None:
        settings = get_settings()
        self._client = AsyncMongoClient(
            settings.mongodb_uri,
            serverSelectionTimeoutMS=settings.mongodb_server_selection_timeout_ms,
            tz_aware=True,
        )
        # A down database should not stop the process. Liveness can still report
        # that the API is up, and the readiness check reports MongoDB separately.
        if await self.ping():
            from app.config.bootstrap import setup_database

            await setup_database(self.database)
            logger.info("MongoDB connection ready for database %s", settings.mongodb_db_name)
            return
        logger.warning("MongoDB is not reachable; readiness will report degraded")

    @property
    def database(self):  # noqa: ANN201
        if self._client is None:
            raise RuntimeError("MongoDB client is not initialized")
        return self._client[get_settings().mongodb_db_name]

    async def close(self) -> None:
        if self._client is None:
            return
        await self._client.close()
        self._client = None

    async def ping(self) -> bool:
        if self._client is None:
            return False
        try:
            await self._client.admin.command("ping")
        except PyMongoError:
            # The driver message can include the connection URI. Do not log it.
            return False
        return True


mongo = MongoConnection()
