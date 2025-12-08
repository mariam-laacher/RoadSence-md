import React, { useEffect, useState } from 'react';
import { MapContainer, TileLayer, GeoJSON, Marker, Popup } from 'react-leaflet';
import axios from 'axios';
import 'leaflet/dist/leaflet.css';
import L from 'leaflet';

delete L.Icon.Default.prototype._getIconUrl;
L.Icon.Default.mergeOptions({
  iconRetinaUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon-2x.png',
  iconUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon.png',
  shadowUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-shadow.png',
});

function MapView() {
  const [segments, setSegments] = useState(null);
  const [detections, setDetections] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchMapData();
  }, []);

  const fetchMapData = async () => {
    try {
      const segmentsRes = await axios.get(`${process.env.REACT_APP_API_EXPORT || 'http://localhost:8086'}/export/map?format=geojson&type=segments`);
      const detectionsRes = await axios.get(`${process.env.REACT_APP_API_EXPORT || 'http://localhost:8086'}/export/map?format=geojson&type=detections`);
      
      setSegments(segmentsRes.data);
      setDetections(detectionsRes.data);
      setLoading(false);
    } catch (error) {
      console.error('Error fetching map data:', error);
      setLoading(false);
    }
  };

  const getColor = (severity) => {
    if (severity >= 8) return '#e74c3c';
    if (severity >= 6) return '#f39c12';
    if (severity >= 4) return '#f1c40f';
    return '#27ae60';
  };

  if (loading) {
    return <div className="card">Chargement de la carte...</div>;
  }

  return (
    <div className="card">
      <h2 className="card-title">Carte des Routes</h2>
      <div className="map-container">
        <MapContainer
          center={[33.5731, -7.5898]}
          zoom={13}
          style={{ height: '100%', width: '100%' }}
        >
          <TileLayer
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          />
          {segments && segments.features.map((feature, idx) => {
            const severity = feature.properties.max_severity || 0;
            return (
              <GeoJSON
                key={idx}
                data={feature}
                style={{
                  color: getColor(severity),
                  weight: 3,
                  opacity: 0.8
                }}
              >
                <Popup>
                  <div>
                    <strong>{feature.properties.road_name || 'Route'}</strong><br />
                    Type: {feature.properties.road_type}<br />
                    Défauts: {feature.properties.defect_count}<br />
                    Gravité max: {severity.toFixed(2)}
                  </div>
                </Popup>
              </GeoJSON>
            );
          })}
          {detections && detections.features.slice(0, 100).map((feature, idx) => {
            const [lng, lat] = feature.geometry.coordinates;
            const severity = feature.properties.severity_score || 0;
            return (
              <Marker key={idx} position={[lat, lng]}>
                <Popup>
                  <div>
                    <strong>Détection #{feature.properties.detection_id}</strong><br />
                    Type: {feature.properties.detection_type}<br />
                    Gravité: {severity.toFixed(2)}<br />
                    Niveau: {feature.properties.risk_level}
                  </div>
                </Popup>
              </Marker>
            );
          })}
        </MapContainer>
      </div>
    </div>
  );
}

export default MapView;



