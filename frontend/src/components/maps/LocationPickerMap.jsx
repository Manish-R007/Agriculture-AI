import React from 'react';
import { MapContainer, TileLayer, Marker, Popup, useMapEvents } from 'react-leaflet';
import L from 'leaflet';

// Fix default Leaflet marker icon paths in Vite builds
delete L.Icon.Default.prototype._getIconUrl;
L.Icon.Default.mergeOptions({
  iconRetinaUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon-2x.png',
  iconUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon.png',
  shadowUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-shadow.png',
});

function ClickSelector({ onSelect }) {
  useMapEvents({
    click(e) {
      onSelect?.({
        lat: Number(e.latlng.lat.toFixed(6)),
        lng: Number(e.latlng.lng.toFixed(6)),
      });
    },
  });
  return null;
}

export default function LocationPickerMap({
  coords,
  onSelect,
  markers = [],
  height = '260px',
  interactive = false,
}) {
  // Default center: Karnataka (Shivamogga region)
  const center =
    coords?.lat && coords?.lng
      ? [coords.lat, coords.lng]
      : markers.length > 0 && markers[0].lat && markers[0].lng
      ? [markers[0].lat, markers[0].lng]
      : [13.9299, 75.5681];

  return (
    <div
      style={{ height }}
      className="w-full rounded-xl overflow-hidden border border-agri-200 z-10 relative"
    >
      <MapContainer center={center} zoom={8} style={{ height: '100%', width: '100%' }}>
        <TileLayer
          attribution="&copy; OpenStreetMap contributors"
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        {interactive && <ClickSelector onSelect={onSelect} />}
        {coords?.lat && coords?.lng && (
          <Marker position={[coords.lat, coords.lng]}>
            <Popup>Selected Location ({coords.lat}, {coords.lng})</Popup>
          </Marker>
        )}
        {markers.map(
          (m) =>
            m.lat &&
            m.lng && (
              <Marker key={m.id || `${m.lat}-${m.lng}`} position={[m.lat, m.lng]}>
                <Popup>
                  <div className="text-xs font-semibold">{m.title}</div>
                  {m.subtitle && <div className="text-xs text-slate-600">{m.subtitle}</div>}
                </Popup>
              </Marker>
            )
        )}
      </MapContainer>
    </div>
  );
}
