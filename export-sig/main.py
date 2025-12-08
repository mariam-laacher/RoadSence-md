import os
import json
import psycopg2
from psycopg2.extras import RealDictCursor
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel
from typing import Optional

app = FastAPI()

db_conn = None

class ExportRequest(BaseModel):
    format: str
    segment_ids: Optional[list] = None
    min_severity: Optional[float] = None

def init_db():
    global db_conn
    db_conn = psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "postgres"),
        database=os.getenv("POSTGRES_DB", "roadsense"),
        user=os.getenv("POSTGRES_USER", "roadsense"),
        password=os.getenv("POSTGRES_PASSWORD", "roadsense")
    )

@app.on_event("startup")
async def startup():
    init_db()

def export_geojson(segment_ids=None, min_severity=None):
    query = """
        WITH segment_data AS (
            SELECT 
                gd.segment_id,
                rs.road_name,
                rs.road_type,
                COUNT(DISTINCT gd.detection_id) as defect_count,
                AVG(ss.severity_score) as avg_severity,
                MAX(ss.severity_score) as max_severity,
                ST_AsGeoJSON(rs.geometry) as geometry
            FROM georeferenced_detections gd
            JOIN detections d ON gd.detection_id = d.id
            JOIN severity_scores ss ON d.id = ss.detection_id
            LEFT JOIN road_segments rs ON gd.segment_id = rs.segment_id
            WHERE gd.segment_id IS NOT NULL
    """
    
    params = []
    conditions = []
    
    if segment_ids:
        placeholders = ','.join(['%s'] * len(segment_ids))
        conditions.append(f"gd.segment_id IN ({placeholders})")
        params.extend(segment_ids)
    
    if min_severity:
        conditions.append("ss.severity_score >= %s")
        params.append(min_severity)
    
    if conditions:
        query += " AND " + " AND ".join(conditions)
    
    query += """
            GROUP BY gd.segment_id, rs.road_name, rs.road_type, rs.geometry
        )
        SELECT 
            segment_id,
            road_name,
            road_type,
            defect_count,
            avg_severity,
            max_severity,
            geometry
        FROM segment_data
    """
    
    cursor = db_conn.cursor(cursor_factory=RealDictCursor)
    cursor.execute(query, params)
    
    features = []
    for row in cursor.fetchall():
        if row["geometry"]:
            geom = json.loads(row["geometry"])
            feature = {
                "type": "Feature",
                "geometry": geom,
                "properties": {
                    "segment_id": row["segment_id"],
                    "road_name": row["road_name"],
                    "road_type": row["road_type"],
                    "defect_count": int(row["defect_count"]),
                    "avg_severity": float(row["avg_severity"]),
                    "max_severity": float(row["max_severity"])
                }
            }
            features.append(feature)
    
    cursor.close()
    
    geojson = {
        "type": "FeatureCollection",
        "features": features
    }
    
    return geojson

def export_detections_geojson(segment_ids=None, min_severity=None):
    query = """
        SELECT 
            gd.id,
            gd.detection_id,
            gd.latitude,
            gd.longitude,
            gd.segment_id,
            d.detection_type,
            ss.severity_score,
            ss.risk_level,
            ST_AsGeoJSON(gd.geometry) as geometry
        FROM georeferenced_detections gd
        JOIN detections d ON gd.detection_id = d.id
        JOIN severity_scores ss ON d.id = ss.detection_id
        WHERE 1=1
    """
    
    params = []
    conditions = []
    
    if segment_ids:
        placeholders = ','.join(['%s'] * len(segment_ids))
        conditions.append(f"gd.segment_id IN ({placeholders})")
        params.extend(segment_ids)
    
    if min_severity:
        conditions.append("ss.severity_score >= %s")
        params.append(min_severity)
    
    if conditions:
        query += " AND " + " AND ".join(conditions)
    
    cursor = db_conn.cursor(cursor_factory=RealDictCursor)
    cursor.execute(query, params)
    
    features = []
    for row in cursor.fetchall():
        if row["geometry"]:
            geom = json.loads(row["geometry"])
            feature = {
                "type": "Feature",
                "geometry": geom,
                "properties": {
                    "id": row["id"],
                    "detection_id": row["detection_id"],
                    "segment_id": row["segment_id"],
                    "detection_type": row["detection_type"],
                    "severity_score": float(row["severity_score"]),
                    "risk_level": row["risk_level"]
                }
            }
            features.append(feature)
    
    cursor.close()
    
    geojson = {
        "type": "FeatureCollection",
        "features": features
    }
    
    return geojson

@app.get("/export/map")
async def export_map(format: str = "geojson", type: str = "segments", segment_ids: Optional[str] = None, min_severity: Optional[float] = None):
    try:
        segment_ids_list = None
        if segment_ids:
            segment_ids_list = segment_ids.split(",")
        
        if format == "geojson":
            if type == "segments":
                geojson = export_geojson(segment_ids_list, min_severity)
            else:
                geojson = export_detections_geojson(segment_ids_list, min_severity)
            
            return JSONResponse(content=geojson)
        else:
            raise HTTPException(status_code=400, detail="Unsupported format")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/export/wms")
async def export_wms():
    try:
        geojson = export_geojson()
        return JSONResponse(content={
            "service": "WMS",
            "version": "1.1.0",
            "request": "GetMap",
            "layers": "roadsense:segments",
            "format": "image/png",
            "geojson": geojson
        })
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/export/wfs")
async def export_wfs():
    try:
        geojson = export_geojson()
        return JSONResponse(content={
            "service": "WFS",
            "version": "1.1.0",
            "request": "GetFeature",
            "typeName": "roadsense:segments",
            "outputFormat": "application/json",
            "features": geojson
        })
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/export")
async def export_data(request: ExportRequest):
    try:
        if request.format == "geojson":
            geojson = export_geojson(request.segment_ids, request.min_severity)
            return JSONResponse(content=geojson)
        else:
            raise HTTPException(status_code=400, detail="Unsupported format")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/health")
async def health():
    return {"status": "ok"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8080)



