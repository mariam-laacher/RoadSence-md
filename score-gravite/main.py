import os
import psycopg2
from psycopg2.extras import RealDictCursor
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel
import xgboost as xgb
import numpy as np
import pickle

app = FastAPI()

db_conn = None
severity_model = None

class SeverityRequest(BaseModel):
    detection_id: int

class SeverityScore(BaseModel):
    detection_id: int
    severity_score: float
    risk_level: str
    factors: dict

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
        CREATE TABLE IF NOT EXISTS severity_scores (
            id SERIAL PRIMARY KEY,
            detection_id INTEGER NOT NULL,
            severity_score FLOAT NOT NULL,
            risk_level VARCHAR(50) NOT NULL,
            size_factor FLOAT,
            depth_factor FLOAT,
            density_factor FLOAT,
            location_factor FLOAT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        
        CREATE INDEX IF NOT EXISTS idx_severity_detection ON severity_scores(detection_id);
    """)
    db_conn.commit()
    cursor.close()

def load_model():
    global severity_model
    model_path = "/app/models/severity_model.pkl"
    if os.path.exists(model_path):
        with open(model_path, 'rb') as f:
            severity_model = pickle.load(f)
    else:
        X_train = np.random.rand(100, 4)
        y_train = np.random.rand(100) * 10
        
        severity_model = xgb.XGBRegressor()
        severity_model.fit(X_train, y_train)
        
        os.makedirs("/app/models", exist_ok=True)
        with open(model_path, 'wb') as f:
            pickle.dump(severity_model, f)

def calculate_severity(detection_data):
    size = detection_data.get("bbox_area", 0.0)
    confidence = detection_data.get("confidence", 0.0)
    density = detection_data.get("local_density", 0.0)
    location_type = detection_data.get("location_type", "urban")
    
    size_factor = min(size / 10000, 1.0)
    depth_factor = confidence
    density_factor = min(density / 10, 1.0)
    location_factor = 1.0 if location_type == "highway" else 0.7
    
    features = np.array([[size_factor, depth_factor, density_factor, location_factor]])
    
    if severity_model:
        score = severity_model.predict(features)[0]
    else:
        score = (size_factor * 0.3 + depth_factor * 0.3 + density_factor * 0.2 + location_factor * 0.2) * 10
    
    score = max(0.0, min(10.0, score))
    
    if score >= 8.0:
        risk_level = "critical"
    elif score >= 6.0:
        risk_level = "high"
    elif score >= 4.0:
        risk_level = "medium"
    else:
        risk_level = "low"
    
    return {
        "severity_score": float(score),
        "risk_level": risk_level,
        "factors": {
            "size_factor": float(size_factor),
            "depth_factor": float(depth_factor),
            "density_factor": float(density_factor),
            "location_factor": float(location_factor)
        }
    }

@app.on_event("startup")
async def startup():
    init_db()
    load_model()

@app.post("/severity/compute")
async def compute_severity(request: SeverityRequest):
    try:
        cursor = db_conn.cursor(cursor_factory=RealDictCursor)
        cursor.execute("""
            SELECT 
                d.id,
                d.detection_type,
                d.confidence,
                (d.bbox_x2 - d.bbox_x1) * (d.bbox_y2 - d.bbox_y1) as bbox_area,
                d.bbox_x1,
                d.bbox_y1,
                d.bbox_x2,
                d.bbox_y2
            FROM detections d
            WHERE d.id = %s
        """, (request.detection_id,))
        
        detection = cursor.fetchone()
        if not detection:
            raise HTTPException(status_code=404, detail="Detection not found")
        
        cursor.execute("""
            SELECT COUNT(*) as count
            FROM detections
            WHERE video_id = (SELECT video_id FROM detections WHERE id = %s)
            AND ABS(bbox_x1 - %s) < 100
            AND ABS(bbox_y1 - %s) < 100
        """, (request.detection_id, detection["bbox_x1"], detection["bbox_y1"]))
        
        density_result = cursor.fetchone()
        local_density = density_result["count"] if density_result else 0
        
        detection_data = {
            "bbox_area": detection["bbox_area"] or 0.0,
            "confidence": detection["confidence"] or 0.0,
            "local_density": float(local_density),
            "location_type": "urban"
        }
        
        severity_result = calculate_severity(detection_data)
        
        cursor.execute("""
            INSERT INTO severity_scores 
            (detection_id, severity_score, risk_level, size_factor, depth_factor, density_factor, location_factor)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            RETURNING id
        """, (
            request.detection_id,
            severity_result["severity_score"],
            severity_result["risk_level"],
            severity_result["factors"]["size_factor"],
            severity_result["factors"]["depth_factor"],
            severity_result["factors"]["density_factor"],
            severity_result["factors"]["location_factor"]
        ))
        
        score_id = cursor.fetchone()[0]
        db_conn.commit()
        
        cursor.execute("""
            UPDATE detections 
            SET severity_score = %s 
            WHERE id = %s
        """, (severity_result["severity_score"], request.detection_id))
        db_conn.commit()
        cursor.close()
        
        return JSONResponse(content={
            "score_id": score_id,
            "detection_id": request.detection_id,
            **severity_result
        })
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/severity/{detection_id}")
async def get_severity(detection_id: int):
    try:
        cursor = db_conn.cursor(cursor_factory=RealDictCursor)
        cursor.execute("""
            SELECT 
                detection_id,
                severity_score,
                risk_level,
                size_factor,
                depth_factor,
                density_factor,
                location_factor
            FROM severity_scores
            WHERE detection_id = %s
            ORDER BY created_at DESC
            LIMIT 1
        """, (detection_id,))
        
        result = cursor.fetchone()
        cursor.close()
        
        if not result:
            raise HTTPException(status_code=404, detail="Severity score not found")
        
        return JSONResponse(content={
            "detection_id": result["detection_id"],
            "severity_score": result["severity_score"],
            "risk_level": result["risk_level"],
            "factors": {
                "size_factor": result["size_factor"],
                "depth_factor": result["depth_factor"],
                "density_factor": result["density_factor"],
                "location_factor": result["location_factor"]
            }
        })
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/health")
async def health():
    return {"status": "ok"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8080)



