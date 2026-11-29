import pytest

from ingestor.airports import AIRPORTS
from ingestor.simulator import (
    FlightSimulator,
    WeatherSimulator,
    flight_category,
    haversine_km,
    initial_bearing,
    intermediate_point,
)

NOW = 1_700_000_000.0


# ---- geometry ---------------------------------------------------------------
def test_haversine_known_distance():
    jfk, lax = AIRPORTS[0], AIRPORTS[6]
    assert haversine_km(jfk.lat, jfk.lon, lax.lat, lax.lon) == pytest.approx(3974, rel=0.01)


def test_intermediate_point_endpoints():
    assert intermediate_point(40, -74, 34, -118, 0) == pytest.approx((40, -74), abs=1e-6)
    assert intermediate_point(40, -74, 34, -118, 1) == pytest.approx((34, -118), abs=1e-6)


def test_bearing_due_east_and_north():
    assert initial_bearing(0, 0, 0, 10) == pytest.approx(90.0)
    assert initial_bearing(0, 0, 10, 0) == pytest.approx(0.0)


# ---- flights ----------------------------------------------------------------
def test_same_seed_gives_same_flights():
    a = FlightSimulator(count=10, seed=42).tick(5, NOW)
    b = FlightSimulator(count=10, seed=42).tick(5, NOW)
    assert a == b


def test_flight_records_have_expected_shape_and_ranges():
    sim = FlightSimulator(count=30, seed=1)
    for _ in range(50):
        records = sim.tick(5, NOW)
    assert len(records) == 30
    assert len({r["id"] for r in records}) == 30
    for r in records:
        assert -90 <= r["lat"] <= 90
        assert -180 <= r["lon"] <= 180
        assert 0 <= r["heading"] < 360
        assert 0 <= r["altitude_ft"] <= 39000
        assert r["speed_kts"] > 0
        assert r["origin"] != r["dest"]
        assert r["observed_at"] == NOW


def test_aircraft_move_between_ticks():
    sim = FlightSimulator(count=1, seed=3)
    first = sim.tick(0, NOW)[0]
    later = sim.tick(5, NOW + 5)[0]
    assert (first["lat"], first["lon"]) != (later["lat"], later["lon"])


def test_aircraft_keep_id_but_get_new_route_after_landing():
    sim = FlightSimulator(count=1, seed=5, time_scale=100_000)  # lands every tick
    first = sim.tick(10, NOW)[0]
    second = sim.tick(10, NOW + 10)[0]
    assert first["id"] == second["id"]
    assert second["origin"] == first["dest"]  # next leg starts where the last ended


def test_altitude_is_low_near_the_ends_and_high_at_cruise():
    sim = FlightSimulator(count=200, seed=9)
    alts = [r["altitude_ft"] for r in sim.tick(0, NOW)]
    assert min(alts) < 10000 < max(alts)


def test_needs_two_airports():
    with pytest.raises(ValueError):
        FlightSimulator(count=1, airports=AIRPORTS[:1])


# ---- weather ----------------------------------------------------------------
@pytest.mark.parametrize(
    "vis, ceiling, expected",
    [
        (10, None, "VFR"),
        (6, 4500, "VFR"),
        (5, None, "MVFR"),   # exactly 5 SM is MVFR
        (10, 3000, "MVFR"),  # exactly 3000 ft is MVFR
        (3, 5000, "MVFR"),
        (2.9, None, "IFR"),
        (10, 999, "IFR"),
        (0.9, None, "LIFR"),
        (10, 499, "LIFR"),
        (0.25, 100, "LIFR"),
    ],
)
def test_flight_category_boundaries(vis, ceiling, expected):
    assert flight_category(vis, ceiling) == expected


def test_weather_has_one_observation_per_airport():
    obs = WeatherSimulator(seed=1).observe(NOW)
    assert [o["icao"] for o in obs] == [a.icao for a in AIRPORTS]
    for o in obs:
        assert o["category"] in {"VFR", "MVFR", "IFR", "LIFR"}
        assert o["category"] == flight_category(o["visibility_sm"], o["ceiling_ft"])
        assert o["raw"].startswith(o["icao"])
        assert o["raw"].endswith("SIMULATED")


def test_bad_weather_episodes_happen_and_last_several_observations():
    sim = WeatherSimulator(seed=7, episode_chance=0.5)
    history = [[o["category"] for o in sim.observe(NOW + i)] for i in range(40)]
    assert any(c in ("IFR", "LIFR") for row in history for c in row)
    first_airport = [row[0] for row in history]
    longest = run = 0
    for c in first_airport:
        run = run + 1 if c != "VFR" else 0
        longest = max(longest, run)
    assert longest >= 3


def test_weather_is_mostly_clear_by_default():
    sim = WeatherSimulator(seed=11)
    cats = [o["category"] for i in range(200) for o in sim.observe(NOW + i)]
    assert cats.count("VFR") / len(cats) > 0.6
