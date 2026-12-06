from app.config import Settings


def test_worker_storage_follows_environment() -> None:
    assert Settings(environment="local", aws_s3_bucket="bucket").uses_s3 is False
    assert Settings(environment="development").uses_s3 is False
    assert Settings(environment="production").uses_s3 is True
    assert Settings(environment="production", storage_backend="local").uses_s3 is False
    assert Settings(environment="local", storage_backend="s3").uses_s3 is True
