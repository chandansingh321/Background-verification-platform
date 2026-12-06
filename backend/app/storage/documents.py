import asyncio
from pathlib import Path

from app.config.settings import Settings, get_settings
from app.core.exceptions import AppError


class LocalStorage:
    """Private files on disk. Nothing here is served as a public static directory."""

    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        candidate = (self.root / key).resolve()
        # A sibling directory such as documents-other must not pass a prefix check.
        if candidate != self.root and not candidate.is_relative_to(self.root):
            raise AppError("Invalid document location.", status_code=400, code="invalid_storage_key")
        return candidate

    async def save(self, key: str, data: bytes, content_type: str) -> None:
        del content_type
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        await asyncio.to_thread(path.write_bytes, data)

    async def read(self, key: str) -> bytes:
        path = self._path(key)
        return await asyncio.to_thread(path.read_bytes)

    async def delete(self, key: str) -> None:
        path = self._path(key)

        def _remove() -> None:
            path.unlink(missing_ok=True)

        await asyncio.to_thread(_remove)


class S3Storage:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def _client(self):  # noqa: ANN202
        import boto3

        return boto3.client(
            "s3",
            region_name=self.settings.aws_region,
            aws_access_key_id=self.settings.aws_access_key_id,
            aws_secret_access_key=self.settings.aws_secret_access_key,
        )

    async def save(self, key: str, data: bytes, content_type: str) -> None:
        client = self._client()
        await asyncio.to_thread(
            client.put_object,
            Bucket=self.settings.aws_s3_bucket,
            Key=key,
            Body=data,
            ContentType=content_type,
        )

    async def read(self, key: str) -> bytes:
        client = self._client()

        def _read() -> bytes:
            response = client.get_object(Bucket=self.settings.aws_s3_bucket, Key=key)
            return response["Body"].read()

        return await asyncio.to_thread(_read)

    async def presign(self, key: str) -> str:
        client = self._client()
        return await asyncio.to_thread(
            client.generate_presigned_url,
            "get_object",
            Params={"Bucket": self.settings.aws_s3_bucket, "Key": key},
            ExpiresIn=self.settings.s3_presign_seconds,
        )

    async def delete(self, key: str) -> None:
        client = self._client()
        await asyncio.to_thread(
            client.delete_object,
            Bucket=self.settings.aws_s3_bucket,
            Key=key,
        )


# local and development keep files on this machine. Staging and production use S3.
_LOCAL_ENVIRONMENTS = frozenset({"local", "development", "dev"})


def uses_s3(settings: Settings | None = None) -> bool:
    current = settings or get_settings()
    choice = current.storage_backend
    if choice == "local":
        return False
    if choice == "s3":
        return True
    return current.environment not in _LOCAL_ENVIRONMENTS


def get_storage() -> LocalStorage | S3Storage:
    settings = get_settings()
    if uses_s3(settings):
        if not (settings.aws_s3_bucket and settings.aws_access_key_id and settings.aws_secret_access_key):
            raise AppError(
                "S3 storage is not configured for this environment.",
                status_code=500,
                code="storage_not_configured",
            )
        return S3Storage(settings)
    root = Path(settings.local_storage_dir)
    if not root.is_absolute():
        root = Path.cwd() / root
    return LocalStorage(root)
