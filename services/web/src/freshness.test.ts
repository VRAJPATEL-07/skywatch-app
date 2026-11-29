import { describe, expect, it } from "vitest";
import { getFeedFreshness, STALE_AFTER_MS } from "./freshness";
import type { Flight } from "./types";

const flight: Flight = {
  id: "flight-1",
  callsign: "SKW101",
  lat: 40.64,
  lon: -73.78,
  altitude_ft: 32_000,
  speed_kts: 420,
  heading: 90,
  origin: "KJFK",
  dest: "KLAX",
  observed_at: "2026-11-29T15:00:00Z",
  is_stale: false,
};

describe("getFeedFreshness", () => {
  it("reports an empty feed without inventing a timestamp", () => {
    expect(getFeedFreshness([], Date.parse(flight.observed_at))).toEqual({
      state: "empty",
      latestObservedAt: null,
      ageSeconds: null,
    });
  });

  it("uses the newest observed position and marks it stale at the threshold", () => {
    const now = Date.parse(flight.observed_at) + STALE_AFTER_MS;
    const result = getFeedFreshness([flight], now);

    expect(result.state).toBe("stale");
    expect(result.latestObservedAt?.getTime()).toBe(
      Date.parse(flight.observed_at),
    );
    expect(result.ageSeconds).toBe(60);
  });

  it("uses the processor stale flag when all returned aircraft are stale", () => {
    expect(
      getFeedFreshness([{ ...flight, is_stale: true }], Date.parse(flight.observed_at))
        .state,
    ).toBe("stale");
  });

  it("does not mark a fresh position stale when a different aircraft is stale", () => {
    const now = Date.parse(flight.observed_at) + 10_000;
    expect(
      getFeedFreshness(
        [flight, { ...flight, id: "flight-2", is_stale: true }],
        now,
      ).state,
    ).toBe("fresh");
  });
});
