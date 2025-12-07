import os
import io
import json
import psycopg2
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from minio import Minio
from minio.error import S3Error
import cv2
import numpy as np
from PIL import Image
from ultralytics import YOLO
import base64

app = FastAPI()

minio_client = None
db_conn = None
model = None

class DetectionRequest(BaseModel):
    video_id: str
    frame_path: str

class DetectionResult(BaseModel):
    video_id: str
    frame_path: str
    detections: list
    confidence: float

def init_minio():
    global minio_client
    endpoint = os.getenv("MINIO_ENDPOINT", "minio:9000")
    access_key = os.getenv("MINIO_ACCESS_KEY", "minioadmin")
    secret_key = os.getenv("MINIO_SECRET_KEY", "minioadmin")
    
    minio_client = Minio(
        endpoint,
        access_key=access_key,
        secret_key=secret_key,
        secure=False
    )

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
        CREATE TABLE IF NOT EXISTS detections (
            id SERIAL PRIMARY KEY,
            video_id VARCHAR(255) NOT NULL,
            frame_path VARCHAR(500) NOT NULL,
            detection_type VARCHAR(50) NOT NULL,
            bbox_x1 FLOAT,
            bbox_y1 FLOAT,
            bbox_x2 FLOAT,
            bbox_y2 FLOAT,
            confidence FLOAT,
            severity_score FLOAT DEFAULT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        
        CREATE TABLE IF NOT EXISTS annotated_frames (
            id SERIAL PRIMARY KEY,
            video_id VARCHAR(255) NOT NULL,
            original_frame_path VARCHAR(500) NOT NULL,
            annotated_frame_path VARCHAR(500) NOT NULL,
            detection_count INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)
    db_conn.commit()
    cursor.close()

def load_model():
    global model
    os.makedirs("/app/models", exist_ok=True)
    model_path = "/app/models/yolov8n.pt"
    if os.path.exists(model_path):
        model = YOLO(model_path)
    else:
        model = YOLO("yolov8n.pt")

def download_image_from_minio(bucket_name, object_name):
    try:
        response = minio_client.get_object(bucket_name, object_name)
        image_data = response.read()
        response.close()
        response.release_conn()
        return image_data
    except S3Error as e:
        raise HTTPException(status_code=404, detail=f"Failed to download image: {str(e)}")

def upload_image_to_minio(bucket_name, object_name, image_data):
    try:
        image_stream = io.BytesIO(image_data)
        minio_client.put_object(
            bucket_name,
            object_name,
            image_stream,
            length=len(image_data),
            content_type="image/jpeg"
        )
    except S3Error as e:
        raise HTTPException(status_code=500, detail=f"Failed to upload image: {str(e)}")

def detect_defects(image_data):
    image = Image.open(io.BytesIO(image_data))
    image_cv = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)
    
    results = model(image_cv, conf=0.25)
    
    detections = []
    for result in results:
        boxes = result.boxes
        for box in boxes:
            cls = int(box.cls[0])
            conf = float(box.conf[0])
            x1, y1, x2, y2 = box.xyxy[0].tolist()
            
            detections.append({
                "class": cls,
                "confidence": conf,
                "bbox": [x1, y1, x2, y2],
                "type": "crack" if cls == 0 else "pothole"
            })
    
    annotated_image = results[0].plot()
    _, buffer = cv2.imencode('.jpg', annotated_image)
    annotated_data = buffer.tobytes()
    
    return detections, annotated_data

@app.on_event("startup")
async def startup():
    init_minio()
    init_db()
    load_model()

@app.post("/detect")
async def detect(request: DetectionRequest):
    try:
        image_data = download_image_from_minio("frames", request.frame_path)
        detections, annotated_image = detect_defects(image_data)
        
        annotated_path = request.frame_path.replace(".jpg", "_annotated.jpg")
        upload_image_to_minio("frames", annotated_path, annotated_image)
        
        cursor = db_conn.cursor()
        for det in detections:
            cursor.execute("""
                INSERT INTO detections 
                (video_id, frame_path, detection_type, bbox_x1, bbox_y1, bbox_x2, bbox_y2, confidence)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                request.video_id,
                request.frame_path,
                det["type"],
                det["bbox"][0],
                det["bbox"][1],
                det["bbox"][2],
                det["bbox"][3],
                det["confidence"]
            ))
        
        cursor.execute("""
            INSERT INTO annotated_frames 
            (video_id, original_frame_path, annotated_frame_path, detection_count)
            VALUES (%s, %s, %s, %s)
        """, (request.video_id, request.frame_path, annotated_path, len(detections)))
        
        db_conn.commit()
        cursor.close()
        
        avg_confidence = sum(d["confidence"] for d in detections) / len(detections) if detections else 0.0
        
        return JSONResponse(content={
            "video_id": request.video_id,
            "frame_path": request.frame_path,
            "detections": detections,
            "annotated_frame_path": annotated_path,
            "confidence": avg_confidence,
            "detection_count": len(detections)
        })
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/health")
async def health():
    return {"status": "ok"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8080)

