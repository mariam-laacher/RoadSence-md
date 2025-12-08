CREATE EXTENSION IF NOT EXISTS postgis;

CREATE TABLE IF NOT EXISTS road_segments (
    id SERIAL PRIMARY KEY,
    segment_id VARCHAR(255) UNIQUE NOT NULL,
    road_name VARCHAR(255),
    road_type VARCHAR(50),
    geometry GEOMETRY(LINESTRING, 4326),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO road_segments (segment_id, road_name, road_type, geometry) VALUES
('segment_001', 'Route Principale', 'highway', ST_GeomFromText('LINESTRING(-7.5898 33.5731, -7.5900 33.5735, -7.5902 33.5740)', 4326)),
('segment_002', 'Avenue Centrale', 'urban', ST_GeomFromText('LINESTRING(-7.5880 33.5720, -7.5885 33.5725, -7.5890 33.5730)', 4326)),
('segment_003', 'Boulevard Nord', 'highway', ST_GeomFromText('LINESTRING(-7.5850 33.5750, -7.5860 33.5760, -7.5870 33.5770)', 4326))
ON CONFLICT (segment_id) DO NOTHING;



