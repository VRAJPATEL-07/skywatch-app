import pytest

from processor.config import Settings


def test_defaults_and_environment_overrides():
    database_url = "postgresql://user:example@database:5432/skywatch"
    defaults = Settings.from_env({"DATABASE_URL": database_url})
    assert defaults.stream_name == "skywatch:events"
    assert defaults.stale_after_seconds == 60

    configured = Settings.from_env(
        {
            "DATABASE_URL": database_url,
            "CONSUMER_NAME": "worker-2",
            "BATCH_SIZE": "20",
            "STALE_AFTER_SECONDS": "90",
        }
    )
    assert (configured.consumer_name, configured.batch_size, configured.stale_after_seconds) == (
        "worker-2",
        20,
        90,
    )


@pytest.mark.parametrize(
    "values",
    [
        {"BATCH_SIZE": "0"},
        {"STALE_AFTER_SECONDS": "0"},
        {"METRICS_PORT": "70000"},
        {"CONSUMER_GROUP": ""},
    ],
)
def test_invalid_configuration_is_rejected(values):
    with pytest.raises(ValueError):
        Settings.from_env({"DATABASE_URL": "postgresql://user:pass@database:5432/skywatch", **values})


def test_database_url_is_required():
    with pytest.raises(ValueError, match="DATABASE_URL"):
        Settings.from_env({})
