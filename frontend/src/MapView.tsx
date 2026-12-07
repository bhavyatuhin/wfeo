import { useEffect, useState } from "react";
import {
  MapContainer,
  TileLayer,
  ScaleControl,
  useMap,
  useMapEvents,
} from "react-leaflet";
import type { LatLng } from "leaflet";
import "leaflet/dist/leaflet.css";

const CITIES = {
  savar: {
    label: "Savar, Bangladesh",
    centre: [23.85, 90.26] as [number, number],
    zoom: 12,
  },
  vadodara: {
    label: "Vadodara, India",
    centre: [22.3072, 73.1812] as [number, number],
    zoom: 12,
  },
};

export type CityId = keyof typeof CITIES;

const BASEMAPS = {
  osm: {
    label: "OpenStreetMap",
    url: "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
    attribution:
      '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
  },

  dark: {
    label: "Carto Dark",
    url: "https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png",
    attribution:
      '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors &copy; <a href="https://carto.com/attributions">CARTO</a>',
  },

  terrain: {
    label: "Topographic",
    url: "https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png",
    attribution:
      'Map data: &copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors, SRTM | Map style: &copy; <a href="https://opentopomap.org">OpenTopoMap</a>',
  },
};

type BasemapId = keyof typeof BASEMAPS;

type MapPoint = {
  lat: number;
  lng: number;
};

type MapViewProps = {
  city: CityId;
  onCityChange: (city: CityId) => void;
  onPointSelect: (point: MapPoint) => void;
};

// Move the map whenever the active study city changes.
function CityViewport({ city }: { city: CityId }) {
  const map = useMap();

  useEffect(() => {
    const location = CITIES[city];

    map.flyTo(location.centre, location.zoom, {
      duration: 1.1,
    });
  }, [city, map]);

  return null;
}

// Custom zoom and reset controls.
function MapControls({ city }: { city: CityId }) {
  const map = useMap();
  const location = CITIES[city];

  return (
    <div className="map-controls">
      <button
        type="button"
        title="Zoom in"
        aria-label="Zoom in"
        onClick={() => map.zoomIn()}
      >
        +
      </button>

      <button
        type="button"
        title="Zoom out"
        aria-label="Zoom out"
        onClick={() => map.zoomOut()}
      >
        −
      </button>

      <span className="map-control-rule" />

      <button
        type="button"
        title={`Return to ${location.label}`}
        aria-label={`Return to ${location.label}`}
        onClick={() =>
          map.flyTo(location.centre, location.zoom, {
            duration: 0.7,
          })
        }
      >
        ⌖
      </button>
    </div>
  );
}

// Track pointer coordinates and map-click coordinates.
function MapEvents({
  onPointerMove,
  onMapClick,
}: {
  onPointerMove: (point: LatLng) => void;
  onMapClick: (point: LatLng) => void;
}) {
  useMapEvents({
    mousemove(event) {
      onPointerMove(event.latlng);
    },

    click(event) {
      onMapClick(event.latlng);
    },
  });

  return null;
}

export default function MapView({
  city,
  onCityChange,
  onPointSelect,
}: MapViewProps) {
  const [basemap, setBasemap] =
    useState<BasemapId>("dark");

  const [pointer, setPointer] =
    useState<LatLng | null>(null);

  const [selectedPoint, setSelectedPoint] =
    useState<LatLng | null>(null);

  const activeBasemap = BASEMAPS[basemap];
  const activeCity = CITIES[city];

  function handleMapClick(point: LatLng) {
    setSelectedPoint(point);

    onPointSelect({
      lat: point.lat,
      lng: point.lng,
    });
  }

  return (
    <div className="map-view-shell">
      <MapContainer
        center={CITIES.savar.centre}
        zoom={CITIES.savar.zoom}
        minZoom={3}
        maxZoom={19}
        className="map"
        zoomControl={false}
        scrollWheelZoom
        attributionControl
      >
        <TileLayer
          key={basemap}
          attribution={activeBasemap.attribution}
          url={activeBasemap.url}
          maxZoom={19}
        />

        <ScaleControl
          position="bottomright"
          imperial={false}
        />

        <CityViewport city={city} />

        <MapControls city={city} />

        <MapEvents
          onPointerMove={setPointer}
          onMapClick={handleMapClick}
        />
      </MapContainer>

      {/* CITY AND BASEMAP SELECTORS */}
      <div className="map-instrument-panel">
        <label htmlFor="city-select">
          STUDY REGION
        </label>

        <select
          id="city-select"
          value={city}
          onChange={(event) => {
            onCityChange(event.target.value as CityId);
            setSelectedPoint(null);
            setPointer(null);
          }}
        >
          {Object.entries(CITIES).map(([id, item]) => (
            <option key={id} value={id}>
              {item.label}
            </option>
          ))}
        </select>

        <label htmlFor="basemap-select">
          MAP STYLE
        </label>

        <select
          id="basemap-select"
          value={basemap}
          onChange={(event) =>
            setBasemap(event.target.value as BasemapId)
          }
        >
          {Object.entries(BASEMAPS).map(([id, item]) => (
            <option key={id} value={id}>
              {item.label}
            </option>
          ))}
        </select>
      </div>

      {/* COORDINATE READOUT */}
      <div className="map-coordinate-panel">
        <div>
          <span className="readout-label">REGION</span>
          <span>{activeCity.label.toUpperCase()}</span>
        </div>

        <div>
          <span className="readout-label">CURSOR</span>
          <span>
            {pointer
              ? `${pointer.lat.toFixed(
                  5,
                )}°, ${pointer.lng.toFixed(5)}°`
              : "MOVE POINTER OVER MAP"}
          </span>
        </div>

        <div>
          <span className="readout-label">SELECTED</span>
          <span>
            {selectedPoint
              ? `${selectedPoint.lat.toFixed(
                  5,
                )}°, ${selectedPoint.lng.toFixed(5)}°`
              : "NONE"}
          </span>
        </div>
      </div>
    </div>
  );
}