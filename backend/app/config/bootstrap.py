from app.config.settings import get_settings
from app.core.logging import get_logger
from app.core.security import hash_password

logger = get_logger(__name__)


async def setup_database(database) -> None:  # noqa: ANN001
    await database.users.create_index("email", unique=True)
    # Admins have no phone. A partial index keeps those rows out of the unique check.
    await database.users.create_index(
        "phone",
        unique=True,
        partialFilterExpression={"phone": {"$type": "string"}},
    )
    await database.applications.create_index("applicant_id")
    await database.applications.create_index("public_id", unique=True)
    await database.applications.create_index("phone")
    await database.documents.create_index("public_id", unique=True)
    await database.documents.create_index("application_id")
    await database.outbox.create_index("public_id", unique=True)
    await database.outbox.create_index("status")
    await database.audits.create_index("application_id")
    await database.otp_challenges.create_index("phone")
    await _ensure_admin(database)


async def _ensure_admin(database) -> None:  # noqa: ANN001
    settings = get_settings()
    existing = await database.users.find_one({"email": settings.admin_email.lower()})
    if existing is not None:
        return
    if settings.environment.lower() == "production" and settings.admin_password == "ChangeMe123!":
        raise RuntimeError("Set ADMIN_PASSWORD before starting in production.")
    await database.users.insert_one(
        {
            "email": settings.admin_email.lower(),
            "name": settings.admin_name,
            "role": "admin",
            "password_hash": hash_password(settings.admin_password),
        }
    )
    logger.info("Seeded examiner account %s", settings.admin_email.lower())
