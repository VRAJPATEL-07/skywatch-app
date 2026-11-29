import type { Flight } from "./types";

export const STALE_AFTER_MS = 60_000;

export interface FeedFreshness {
  state: "empty" | "fresh" | "stale";
  latestObservedAt: Date | null;
  ageSeconds: number | null;
}

export function getFeedFreshness(
  flights: readonly Flight[],
  now = Date.now(),
): FeedFreshness {
  const validTimes = flights
    .map((flight) => Date.parse(flight.observed_at))
    .filter(Number.isFinite);

  if (validTimes.length === 0) {
    return { state: "empty", latestObservedAt: null, ageSeconds: null };
  }

  const latestTime = Math.max(...validTimes);
  const ageSeconds = Math.max(0, Math.floor((now - latestTime) / 1000));
  const allFlightsMarkedStale =
    flights.length > 0 && flights.every((flight) => flight.is_stale);

  return {
    state:
      now - latestTime >= STALE_AFTER_MS || allFlightsMarkedStale
        ? "stale"
        : "fresh",
    latestObservedAt: new Date(latestTime),
    ageSeconds,
  };
}
