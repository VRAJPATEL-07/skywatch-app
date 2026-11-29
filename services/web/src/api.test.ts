import { afterEach, describe, expect, it, vi } from "vitest";
import { getAirportBriefing, getApiStatus, getFlights } from "./api";

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("API client", () => {
  it("loads the existing flight-list route through the relative proxy path", async () => {
    const response = { count: 0, flights: [] };
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify(response), {
        headers: { "Content-Type": "application/json" },
      }),
    );
    vi.stubGlobal("fetch", fetchMock);

    await expect(getFlights()).resolves.toEqual(response);
    expect(fetchMock).toHaveBeenCalledWith("/api/flights?limit=500", {
      signal: undefined,
    });
  });

  it("uses the real dependency status fields", async () => {
    const response = { status: "ok", database: "ok", redis: "ok" };
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify(response), {
          headers: { "Content-Type": "application/json" },
        }),
      ),
    );

    await expect(getApiStatus()).resolves.toEqual(response);
  });

  it("encodes airport codes and surfaces API error details", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ detail: "Airport not found" }), {
        status: 404,
        headers: { "Content-Type": "application/json" },
      }),
    );
    vi.stubGlobal("fetch", fetchMock);

    await expect(getAirportBriefing("AB C")).rejects.toThrow("Airport not found");
    expect(fetchMock).toHaveBeenCalledWith("/api/airports/AB%20C/briefing", {
      signal: undefined,
    });
  });
});
