import pytest

from ingestor.config import Settings


def test_defaults():
    s = Settings.from_env({})
    assert s.mode == "simulator"
    assert s.sim_seed is None
    assert s.metrics_port == 8001


def test_env_overrides():
    s = Settings.from_env(
        {"MODE": "SIMULATOR", "SIM_FLIGHTS": "7", "SIM_SEED": "42", "REDIS_URL": "redis://r:1/2"}
    )
    assert (s.sim_flights, s.sim_seed, s.redis_url) == (7, 42, "redis://r:1/2")


def test_invalid_mode_is_rejected():
    with pytest.raises(ValueError):
        Settings.from_env({"MODE": "banana"})


def test_zero_flights_is_rejected():
    with pytest.raises(ValueError):
        Settings.from_env({"SIM_FLIGHTS": "0"})
