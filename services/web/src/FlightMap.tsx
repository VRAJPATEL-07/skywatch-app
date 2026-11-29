import { useEffect, useRef } from "react";
import L from "leaflet";
import {
  CircleMarker,
  MapContainer,
  Marker,
  Popup,
  TileLayer,
  useMap,
} from "react-leaflet";
import type { Flight } from "./types";
import { formatNumber, formatTimestamp } from "./format";

interface FlightMapProps {
  flights: Flight[];
  selectedFlight: Flight | null;
  onSelectFlight: (flight: Flight) => void;
}

const INITIAL_CENTER: L.LatLngExpression = [39.2, -96.5];

function aircraftIcon(heading: number): L.DivIcon {
  const rotation = Number.isFinite(heading) ? heading : 0;
  return L.divIcon({
    className: "aircraft-marker",
    html: `<span class="aircraft-marker__glyph" style="transform:rotate(${rotation}deg)" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M12 2.2 15 9l6.2 3.2v2L15 13l-1.8 7.1L12 21l-1.2-.9L9 13l-6.2 1.2v-2L9 9l3-6.8Z"/></svg></span>`,
    iconSize: [36, 36],
    iconAnchor: [18, 18],
  });
}

function SelectedFlightFocus({ flight }: { flight: Flight | null }) {
  const map = useMap();
  const focusedFlightId = useRef<string | null>(null);

  useEffect(() => {
    if (!flight) {
      focusedFlightId.current = null;
    } else if (focusedFlightId.current !== flight.id) {
      focusedFlightId.current = flight.id;
      map.flyTo([flight.lat, flight.lon], Math.max(map.getZoom(), 6), {
        duration: 0.6,
      });
    }
  }, [flight, map]);

  return null;
}

function InitialFlightBounds({ flights }: { flights: Flight[] }) {
  const map = useMap();
  const hasFittedFlights = useRef(false);

  useEffect(() => {
    if (hasFittedFlights.current || flights.length === 0) return;

    const positions = flights
      .filter(
        (flight) =>
          Number.isFinite(flight.lat) &&
          Number.isFinite(flight.lon) &&
          flight.lat >= -90 &&
          flight.lat <= 90 &&
          flight.lon >= -180 &&
          flight.lon <= 180,
      )
      .map((flight) => [flight.lat, flight.lon] as L.LatLngTuple);

    if (positions.length > 0) {
      map.fitBounds(L.latLngBounds(positions), {
        padding: [36, 36],
        maxZoom: 6,
      });
      hasFittedFlights.current = true;
    }
  }, [flights, map]);

  return null;
}

export function FlightMap({
  flights,
  selectedFlight,
  onSelectFlight,
}: FlightMapProps) {
  return (
    <MapContainer
      center={INITIAL_CENTER}
      zoom={4}
      minZoom={2}
      maxZoom={12}
      scrollWheelZoom
      className="flight-map__canvas"
    >
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
        url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
      />
      <InitialFlightBounds flights={flights} />
      <SelectedFlightFocus flight={selectedFlight} />
      {flights.map((flight) => {
        if (
          !Number.isFinite(flight.lat) ||
          !Number.isFinite(flight.lon) ||
          flight.lat < -90 ||
          flight.lat > 90 ||
          flight.lon < -180 ||
          flight.lon > 180
        ) {
          return null;
        }

        return (
          <Marker
            key={flight.id}
            position={[flight.lat, flight.lon]}
            icon={aircraftIcon(flight.heading)}
            eventHandlers={{ click: () => onSelectFlight(flight) }}
            title={flight.callsign || flight.id}
          >
            <Popup className="flight-popup">
              <strong>{flight.callsign || flight.id}</strong>
              <span>
                {flight.origin} → {flight.dest}
              </span>
              <span>{formatNumber(flight.altitude_ft)} ft</span>
              <span>{formatTimestamp(flight.observed_at)}</span>
              <button
                type="button"
                onClick={() => onSelectFlight(flight)}
                className="flight-popup__action"
              >
                View flight
              </button>
            </Popup>
          </Marker>
        );
      })}
      {selectedFlight && (
        <CircleMarker
          center={[selectedFlight.lat, selectedFlight.lon]}
          radius={14}
          pathOptions={{
            color: "#78d6ff",
            weight: 1,
            fillOpacity: 0,
          }}
          interactive={false}
        />
      )}
    </MapContainer>
  );
}
