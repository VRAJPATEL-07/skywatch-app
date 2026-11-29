import { useCallback, useEffect, useMemo, useState } from "react";
import type { FormEvent } from "react";
import { getApiStatus, getAirportBriefing, getFlights } from "./api";
import { FlightMap } from "./FlightMap";
import { formatNumber, formatTimestamp } from "./format";
import { getFeedFreshness } from "./freshness";
import type { ApiStatus, AirportBriefing, Flight } from "./types";

const FLIGHT_REFRESH_MS = 5_000;
const STATUS_REFRESH_MS = 10_000;

function StatusPill({
  label,
  value,
}: {
  label: string;
  value: string | undefined;
}) {
  const state = value === "ok" ? "ok" : value ? "degraded" : "unknown";
  return (
    <span className={`service-status service-status--${state}`}>
      <span className="service-status__dot" />
      {label} <strong>{value ?? "checking"}</strong>
    </span>
  );
}

function FlightDetails({ flight }: { flight: Flight | null }) {
  if (!flight) {
    return (
      <div className="empty-selection">
        <span className="empty-selection__icon" aria-hidden="true">
          ◈
        </span>
        <strong>Select an aircraft</strong>
        <span>Choose a flight from the list or map to inspect its details.</span>
      </div>
    );
  }

  return (
    <div className="flight-details">
      <div className="flight-details__route">
        <div>
          <span className="eyebrow">ORIGIN</span>
          <strong>{flight.origin}</strong>
        </div>
        <span aria-hidden="true" className="flight-details__route-line">
          ──→
        </span>
        <div>
          <span className="eyebrow">DESTINATION</span>
          <strong>{flight.dest}</strong>
        </div>
      </div>
      <div className="detail-grid">
        <div className="detail-item">
          <span className="eyebrow">ALTITUDE</span>
          <strong>{formatNumber(flight.altitude_ft)} <small>ft</small></strong>
        </div>
        <div className="detail-item">
          <span className="eyebrow">GROUND SPEED</span>
          <strong>{formatNumber(flight.speed_kts)} <small>kts</small></strong>
        </div>
        <div className="detail-item">
          <span className="eyebrow">HEADING</span>
          <strong>
            {formatNumber(Math.round(flight.heading))} <small>°</small>
          </strong>
        </div>
        <div className="detail-item">
          <span className="eyebrow">POSITION</span>
          <strong className="detail-item__coordinates">
            {flight.lat.toFixed(2)}, {flight.lon.toFixed(2)}
          </strong>
        </div>
      </div>
      <div className="detail-footer">
        <span>Last position</span>
        <strong>{formatTimestamp(flight.observed_at)}</strong>
      </div>
      {flight.is_stale && (
        <p className="inline-warning">This aircraft position is stale.</p>
      )}
    </div>
  );
}

function AirportPanel({
  briefing,
  loading,
  error,
}: {
  briefing: AirportBriefing | null;
  loading: boolean;
  error: string | null;
}) {
  if (loading) {
    return <p className="panel-message">Loading airport briefing…</p>;
  }
  if (error) {
    return <p className="panel-message panel-message--error">{error}</p>;
  }
  if (!briefing) {
    return <p className="panel-message">Enter an ICAO code to load a briefing.</p>;
  }

  const weather = briefing.weather;
  return (
    <div className="airport-briefing">
      <div className="airport-briefing__title">
        <div>
          <span className="eyebrow">AIRPORT</span>
          <strong>{briefing.airport.icao}</strong>
        </div>
        <span
          className={`category-badge${weather ? ` category-badge--${weather.category.toLowerCase()}` : ""}`}
        >
          {weather?.category ?? "NO WX"}
        </span>
      </div>
      <p className="airport-briefing__name">{briefing.airport.name}</p>
      {briefing.alerts.length > 0 && (
        <div className="airport-alert">
          <span aria-hidden="true">!</span>
          {briefing.alerts.map((alert) => (
            <strong key={alert}>{alert.replaceAll("_", " ")}</strong>
          ))}
        </div>
      )}
      {!weather ? (
        <p className="weather-unavailable">Weather observations are not available yet.</p>
      ) : (
        <>
          <div className="weather-grid">
            <div className="detail-item">
              <span className="eyebrow">VISIBILITY</span>
              <strong>{formatNumber(weather.visibility_sm)} <small>sm</small></strong>
            </div>
            <div className="detail-item">
              <span className="eyebrow">CEILING</span>
              <strong>
                {weather.ceiling_ft === null
                  ? "Clear"
                  : `${formatNumber(weather.ceiling_ft)} ft`}
              </strong>
            </div>
            <div className="detail-item">
              <span className="eyebrow">WIND</span>
              <strong>
                {formatNumber(weather.wind_dir)}° / {formatNumber(weather.wind_kts)} kts
              </strong>
            </div>
            <div className="detail-item">
              <span className="eyebrow">OBSERVED</span>
              <strong>{formatTimestamp(weather.observed_at)}</strong>
            </div>
          </div>
          {weather.raw && <p className="weather-raw">{weather.raw}</p>}
        </>
      )}
    </div>
  );
}

export default function App() {
  const [flights, setFlights] = useState<Flight[]>([]);
  const [flightLoading, setFlightLoading] = useState(true);
  const [flightError, setFlightError] = useState<string | null>(null);
  const [flightRetry, setFlightRetry] = useState(0);
  const [status, setStatus] = useState<ApiStatus | null>(null);
  const [statusError, setStatusError] = useState(false);
  const [selectedFlightId, setSelectedFlightId] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [clock, setClock] = useState(Date.now());
  const [airportInput, setAirportInput] = useState("KJFK");
  const [airportQuery, setAirportQuery] = useState({ code: "KJFK", request: 0 });
  const [briefing, setBriefing] = useState<AirportBriefing | null>(null);
  const [airportLoading, setAirportLoading] = useState(true);
  const [airportError, setAirportError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    let inFlight = false;
    const controller = new AbortController();

    const refresh = async () => {
      if (inFlight) return;
      inFlight = true;
      try {
        const result = await getFlights(controller.signal);
        if (active) {
          setFlights(result.flights);
          setFlightError(null);
        }
      } catch (error) {
        if (active && !controller.signal.aborted) {
          setFlightError(
            error instanceof Error ? error.message : "Unable to load flights.",
          );
        }
      } finally {
        inFlight = false;
        if (active) setFlightLoading(false);
      }
    };

    void refresh();
    const timer = window.setInterval(() => void refresh(), FLIGHT_REFRESH_MS);
    return () => {
      active = false;
      controller.abort();
      window.clearInterval(timer);
    };
  }, [flightRetry]);

  useEffect(() => {
    let active = true;
    let inFlight = false;
    const controller = new AbortController();
    const refresh = async () => {
      if (inFlight) return;
      inFlight = true;
      try {
        const result = await getApiStatus(controller.signal);
        if (active) {
          setStatus(result);
          setStatusError(false);
        }
      } catch {
        if (active && !controller.signal.aborted) setStatusError(true);
      } finally {
        inFlight = false;
      }
    };

    void refresh();
    const timer = window.setInterval(() => void refresh(), STATUS_REFRESH_MS);
    return () => {
      active = false;
      controller.abort();
      window.clearInterval(timer);
    };
  }, []);

  useEffect(() => {
    const timer = window.setInterval(() => setClock(Date.now()), 5_000);
    return () => window.clearInterval(timer);
  }, []);

  useEffect(() => {
    let active = true;
    const controller = new AbortController();
    setAirportLoading(true);
    setAirportError(null);
    setBriefing(null);

    getAirportBriefing(airportQuery.code, controller.signal)
      .then((result) => {
        if (active) setBriefing(result);
      })
      .catch((error: unknown) => {
        if (active && !controller.signal.aborted) {
          setAirportError(
            error instanceof Error ? error.message : "Unable to load briefing.",
          );
        }
      })
      .finally(() => {
        if (active) setAirportLoading(false);
      });

    return () => {
      active = false;
      controller.abort();
    };
  }, [airportQuery]);

  const freshness = useMemo(
    () => getFeedFreshness(flights, clock),
    [flights, clock],
  );
  const selectedFlight =
    flights.find((flight) => flight.id === selectedFlightId) ?? null;
  const filteredFlights = useMemo(() => {
    const query = search.trim().toLowerCase();
    if (!query) return flights;
    return flights.filter((flight) =>
      `${flight.callsign} ${flight.id} ${flight.origin} ${flight.dest}`
        .toLowerCase()
        .includes(query),
    );
  }, [flights, search]);

  const selectFlight = useCallback((flight: Flight) => {
    setSelectedFlightId(flight.id);
  }, []);

  const submitAirport = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const code = airportInput.trim().toUpperCase();
    if (!/^[A-Z]{4}$/.test(code)) {
      setAirportError("Enter a valid four-letter ICAO code.");
      return;
    }
    setAirportQuery((current) => ({ code, request: current.request + 1 }));
  };

  const freshnessMessage =
    freshness.state === "stale"
      ? `Flight data is stale${freshness.ageSeconds === null ? "" : ` · ${freshness.ageSeconds}s since last position`}.`
      : freshness.state === "empty"
        ? "Waiting for the first flight position."
        : null;

  return (
    <main className="dashboard">
      <header className="topbar">
        <div className="brand">
          <div className="brand__mark" aria-hidden="true">
            <svg viewBox="0 0 36 36">
              <path d="M18 3 22 14l10 5-10 2-3 11-3-11-10-2 10-5Z" />
            </svg>
          </div>
          <div>
            <strong>SKYWATCH</strong>
            <span>FLIGHT OPERATIONS</span>
          </div>
        </div>
        <div className="topbar__right">
          <div className="system-status" aria-label="Service status">
            <StatusPill label="API" value={status?.status} />
            <StatusPill label="DB" value={status?.database} />
            <StatusPill label="REDIS" value={status?.redis} />
          </div>
          <div className="topbar__clock">
            <span className="live-dot" />
            LIVE TRACKING
          </div>
        </div>
      </header>

      <div className="dashboard__content">
        <aside className="flight-sidebar">
          <div className="panel-heading">
            <div>
              <span className="eyebrow">AIRSPACE MONITOR</span>
              <h1>Flights <span>{flights.length}</span></h1>
            </div>
            <button
              type="button"
              className="icon-button"
              title="Refresh flights"
              aria-label="Refresh flights"
              onClick={() => setFlightRetry((value) => value + 1)}
            >
              ↻
            </button>
          </div>
          <label className="search-field">
            <span className="sr-only">Search flights</span>
            <svg viewBox="0 0 20 20" aria-hidden="true">
              <circle cx="8.5" cy="8.5" r="5.5" />
              <path d="m13 13 4 4" />
            </svg>
            <input
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Search callsign or route"
            />
          </label>
          <div className="flight-list" aria-live="polite">
            {flightLoading && flights.length === 0 ? (
              <div className="list-state">Loading flight data…</div>
            ) : flightError && flights.length === 0 ? (
              <div className="list-state list-state--error">
                <strong>Unable to load flights</strong>
                <span>{flightError}</span>
                <button
                  type="button"
                  onClick={() => setFlightRetry((value) => value + 1)}
                >
                  Try again
                </button>
              </div>
            ) : filteredFlights.length === 0 ? (
              <div className="list-state">
                {flights.length === 0
                  ? "No aircraft are reporting positions."
                  : "No flights match your search."}
              </div>
            ) : (
              filteredFlights.map((flight) => (
                <button
                  type="button"
                  key={flight.id}
                  className={`flight-row${selectedFlightId === flight.id ? " flight-row--selected" : ""}`}
                  onClick={() => selectFlight(flight)}
                >
                  <span className="flight-row__icon" aria-hidden="true">
                    ↗
                  </span>
                  <span className="flight-row__main">
                    <strong>{flight.callsign || flight.id}</strong>
                    <span>
                      {flight.origin} <i>→</i> {flight.dest}
                    </span>
                  </span>
                  <span className="flight-row__meta">
                    <strong>{formatNumber(flight.altitude_ft)} ft</strong>
                    <span className={flight.is_stale ? "text-stale" : ""}>
                      {flight.is_stale ? "STALE" : `${Math.round(flight.speed_kts)} kts`}
                    </span>
                  </span>
                </button>
              ))
            )}
          </div>
          <div className="sidebar-footer">
            <span>{filteredFlights.length} displayed</span>
            <span>Refresh · 5 sec</span>
          </div>
        </aside>

        <section className="map-panel" aria-label="Live flight map">
          <div className="map-panel__toolbar">
            <div>
              <span className="eyebrow">LIVE AIRSPACE</span>
              <strong>Flight map</strong>
            </div>
            <div className="map-legend">
              <span><i className="legend-dot" /> Aircraft</span>
              <span className="map-refresh">
                {flightLoading ? "UPDATING" : "AUTO-REFRESH"}
              </span>
            </div>
          </div>
          <div className="map-panel__canvas">
            <FlightMap
              flights={flights}
              selectedFlight={selectedFlight}
              onSelectFlight={selectFlight}
            />
            {flightError && flights.length > 0 && (
              <div className="map-notice map-notice--warning">
                Refresh failed: {flightError}. Showing last received positions.
              </div>
            )}
            {freshnessMessage && (
              <div
                className={`map-notice ${freshness.state === "stale" ? "map-notice--warning" : ""}`}
                role={freshness.state === "stale" ? "alert" : "status"}
              >
                {freshness.state === "stale" && <span aria-hidden="true">!</span>}
                {freshnessMessage}
              </div>
            )}
          </div>
          <div className="map-panel__footer">
            <span>
              LAST POSITION UPDATE <strong>{formatTimestamp(freshness.latestObservedAt)}</strong>
            </span>
            {statusError && (
              <span className="text-stale">Dependency status unavailable</span>
            )}
          </div>
        </section>

        <aside className="detail-sidebar">
          <section className="detail-section">
            <div className="section-title">
              <span className="section-title__icon" aria-hidden="true">⌁</span>
              <div>
                <span className="eyebrow">AIRCRAFT</span>
                <h2>{selectedFlight?.callsign || "Flight details"}</h2>
              </div>
            </div>
            <FlightDetails flight={selectedFlight} />
          </section>

          <section className="detail-section airport-section">
            <div className="section-title">
              <span className="section-title__icon section-title__icon--airport" aria-hidden="true">⌖</span>
              <div>
                <span className="eyebrow">WEATHER &amp; CONDITIONS</span>
                <h2>Airport briefing</h2>
              </div>
            </div>
            <form className="airport-search" onSubmit={submitAirport}>
              <label htmlFor="airport-code">ICAO CODE</label>
              <div>
                <input
                  id="airport-code"
                  value={airportInput}
                  onChange={(event) => setAirportInput(event.target.value)}
                  maxLength={4}
                  pattern="[A-Za-z]{4}"
                  title="Enter a four-letter ICAO code"
                  aria-label="Airport ICAO code"
                  required
                />
                <button type="submit" aria-label="Load airport briefing">
                  →
                </button>
              </div>
            </form>
            <AirportPanel
              briefing={briefing}
              loading={airportLoading}
              error={airportError}
            />
          </section>

          <section className="dependency-card">
            <span className="eyebrow">SYSTEM STATUS</span>
            {status ? (
              <>
                <div className="dependency-card__row">
                  <span>Database</span>
                  <StatusPill label="" value={status.database} />
                </div>
                <div className="dependency-card__row">
                  <span>Redis stream</span>
                  <StatusPill label="" value={status.redis} />
                </div>
              </>
            ) : (
              <p>{statusError ? "Unable to reach status endpoint." : "Checking dependencies…"}</p>
            )}
          </section>
          <div className="disclaimer">
            Simulated data for learning purposes only. Not for operational use.
          </div>
        </aside>
      </div>
    </main>
  );
}
