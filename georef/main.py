import os
import psycopg2
from psycopg2.extras import RealDictCursor
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from shapely.geometry import Point
from shapely.wkt import loads
import json

app = FastAPI()

db_conn = None

class GeoRefRequest(BaseModel):
    detection_id: int
    latitude: float
    longitude: float

class RoadSegment(BaseModel):
    segment_id: str
    geometry: dict
    road_name: str
    road_type: str

def init_db():
    global db_conn
    db_conn = psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "postgres"),
        database=os.getenv("POSTGRES_DB", "roadsense"),
        user=os.getenv("POSTGRES_USER", "roadsense"),
        password=os.getenv("POSTGRES_PASSWORD", "roadsense")
    )
    
    cursor = db_conn.cursor()
    cursor.execute("""
        CREATE EXTENSION IF NOT EXISTS postgis;
        
        CREATE TABLE IF NOT EXISTS road_segments (
            id SERIAL PRIMARY KEY,
            segment_id VARCHAR(255) UNIQUE NOT NULL,
            road_name VARCHAR(255),
            road_type VARCHAR(50),
            geometry GEOMETRY(LINESTRING, 4326),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        
        CREATE TABLE IF NOT EXISTS georeferenced_detections (
            id SERIAL PRIMARY KEY,
            detection_id INTEGER NOT NULL,
            latitude FLOAT NOT NULL,
            longitude FLOAT NOT NULL,
            segment_id VARCHAR(255),
            distance_to_segment FLOAT,
            geometry GEOMETRY(POINT, 4326),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        
        CREATE INDEX IF NOT EXISTS idx_georef_geom ON georeferenced_detections USING GIST (geometry);
        CREATE INDEX IF NOT EXISTS idx_segments_geom ON road_segments USING GIST (geometry);
    """)
    db_conn.commit()
    cursor.close()

def find_nearest_segment(lat, lon):
    cursor = db_conn.cursor(cursor_factory=RealDictCursor)
    
    point = Point(lon, lat)
    point_wkt = point.wkt
    
    cursor.execute("""
        SELECT 
            segment_id,
            road_name,
            road_type,
            ST_AsGeoJSON(geometry) as geometry,
            ST_Distance(
                ST_Transform(ST_SetSRID(ST_MakePoint(%s, %s), 4326), 3857),
                ST_Transform(geometry, 3857)
            ) as distance
        FROM road_segments
        ORDER BY geometry <-> ST_SetSRID(ST_MakePoint(%s, %s), 4326)
        LIMIT 1
    """, (lon, lat, lon, lat))
    
    result = cursor.fetchone()
    cursor.close()
    
    if result:
        return {
            "segment_id": result["segment_id"],
            "road_name": result["road_name"],
            "road_type": result["road_type"],
            "geometry": json.loads(result["geometry"]),
            "distance": result["distance"]
        }
    return None

@app.on_event("startup")
async def startup():
    init_db()

@app.post("/georef")
async def georeference(request: GeoRefRequest):
    try:
        segment = find_nearest_segment(request.latitude, request.longitude)
        
        cursor = db_conn.cursor()
        cursor.execute("""
            INSERT INTO georeferenced_detections 
            (detection_id, latitude, longitude, segment_id, distance_to_segment, geometry)
            VALUES (%s, %s, %s, %s, %s, ST_SetSRID(ST_MakePoint(%s, %s), 4326))
            RETURNING id
        """, (
            request.detection_id,
            request.latitude,
            request.longitude,
            segment["segment_id"] if segment else None,
            segment["distance"] if segment else None,
            request.longitude,
            request.latitude
        ))
        
        georef_id = cursor.fetchone()[0]
        db_conn.commit()
        cursor.close()
        
        return JSONResponse(content={
            "georef_id": georef_id,
            "detection_id": request.detection_id,
            "latitude": request.latitude,
            "longitude": request.longitude,
            "segment": segment
        })
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/segments")
async def get_segments():
    try:
        cursor = db_conn.cursor(cursor_factory=RealDictCursor)
        cursor.execute("""
            SELECT 
                segment_id,
                road_name,
                road_type,
                ST_AsGeoJSON(geometry) as geometry
            FROM road_segments
            LIMIT 100
        """)
        
        segments = []
        for row in cursor.fetchall():
            segments.append({
                "segment_id": row["segment_id"],
                "road_name": row["road_name"],
                "road_type": row["road_type"],
                "geometry": json.loads(row["geometry"])
            })
        
        cursor.close()
        return JSONResponse(content={"segments": segments})
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/detections/geo")
async def get_georeferenced_detections():
    try:
        cursor = db_conn.cursor(cursor_factory=RealDictCursor)
        cursor.execute("""
            SELECT 
                gd.id,
                gd.detection_id,
                gd.latitude,
                gd.longitude,
                gd.segment_id,
                gd.distance_to_segment,
                ST_AsGeoJSON(gd.geometry) as geometry
            FROM georeferenced_detections gd
            ORDER BY gd.created_at DESC
            LIMIT 100
        """)
        
        detections = []
        for row in cursor.fetchall():
            detections.append({
                "id": row["id"],
                "detection_id": row["detection_id"],
                "latitude": row["latitude"],
                "longitude": row["longitude"],
                "segment_id": row["segment_id"],
                "distance_to_segment": row["distance_to_segment"],
                "geometry": json.loads(row["geometry"]) if row["geometry"] else None
            })
        
        cursor.close()
        return JSONResponse(content={"detections": detections})
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/health")
async def health():
    return {"status": "ok"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8080)



