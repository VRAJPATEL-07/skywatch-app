import type { ApiStatus, AirportBriefing, FlightListResponse } from "./types";

async function requestJson<T>(path: string, signal?: AbortSignal): Promise<T> {
  const response = await fetch(path, { signal });
  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try {
      const body = (await response.json()) as { detail?: unknown };
      if (typeof body.detail === "string") {
        message = body.detail;
      }
    } catch {
      // Keep the HTTP status message when the server does not return JSON.
    }
    throw new Error(message);
  }

  return (await response.json()) as T;
}

export function getFlights(signal?: AbortSignal): Promise<FlightListResponse> {
  return requestJson<FlightListResponse>("/api/flights?limit=500", signal);
}

export function getApiStatus(signal?: AbortSignal): Promise<ApiStatus> {
  return requestJson<ApiStatus>("/api/status", signal);
}

export function getAirportBriefing(
  icao: string,
  signal?: AbortSignal,
): Promise<AirportBriefing> {
  return requestJson<AirportBriefing>(
    `/api/airports/${encodeURIComponent(icao)}/briefing`,
    signal,
  );
}
