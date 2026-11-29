export interface Flight {
  id: string;
  callsign: string;
  lat: number;
  lon: number;
  altitude_ft: number;
  speed_kts: number;
  heading: number;
  origin: string;
  dest: string;
  observed_at: string;
  is_stale: boolean;
}

export interface FlightListResponse {
  count: number;
  flights: Flight[];
}

export interface AirportBriefing {
  airport: {
    icao: string;
    name: string;
    lat: number;
    lon: number;
  };
  weather: {
    observed_at: string;
    visibility_sm: number;
    ceiling_ft: number | null;
    wind_dir: number;
    wind_kts: number;
    category: string;
    raw: string;
    low_visibility: boolean;
  } | null;
  alerts: string[];
}

export interface ApiStatus {
  status: "ok" | "degraded";
  database: "ok" | "unavailable";
  redis: "ok" | "unavailable";
}
