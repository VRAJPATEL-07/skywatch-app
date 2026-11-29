import pytest

from skywatch_api.config import Settings


def test_database_url_is_required():
    with pytest.raises(ValueError, match="DATABASE_URL"):
        Settings.from_env({})


def test_environment_overrides_api_settings():
    settings = Settings.from_env(
        {
            "DATABASE_URL": "postgresql://api:example@database:5432/skywatch",
            "REDIS_URL": "redis://cache:6379/1",
            "STALE_AFTER_SECONDS": "120",
        }
    )

    assert settings.database_url == "postgresql://api:example@database:5432/skywatch"
    assert settings.redis_url == "redis://cache:6379/1"
    assert settings.stale_after_seconds == 120


def test_stale_threshold_must_be_positive():
    with pytest.raises(ValueError, match="STALE_AFTER_SECONDS"):
        Settings.from_env(
            {
                "DATABASE_URL": "postgresql://user:example@database:5432/skywatch",
                "STALE_AFTER_SECONDS": "0",
            }
        )
