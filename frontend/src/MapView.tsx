import "leaflet/dist/leaflet.css";
import { MapContainer, TileLayer } from "react-leaflet";

// Orientation only: an approximate centre for Savar. This is NOT the study area (see PHASE_TRACKER.md).
const SAVAR_APPROX_CENTRE: [number, number] = [23.85, 90.26];

export default function MapView() {
  return (
    <MapContainer center={SAVAR_APPROX_CENTRE} zoom={12} className="map" aria-label="Map of Savar">
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
        url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
      />
    </MapContainer>
  );
}
