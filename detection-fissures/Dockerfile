FROM python:3.10-slim

WORKDIR /app

RUN apt-get update && apt-get install -y \
    build-essential \
    libgl1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .

RUN pip install --upgrade pip

RUN pip install --no-cache-dir --timeout 600 --retries 5 \
    fastapi==0.104.1 \
    uvicorn==0.24.0 \
    pydantic==2.5.0 \
    minio==7.2.0 \
    psycopg2-binary==2.9.9 \
    pillow==10.1.0 \
    numpy==1.24.3 \
    requests==2.31.0

RUN pip install --no-cache-dir opencv-python==4.8.1.78 --timeout 1000 --retries 5

RUN pip install --no-cache-dir torch==2.1.0 torchvision==0.16.0 --timeout 1000 --retries 5

RUN pip install --no-cache-dir ultralytics==8.0.196 --timeout 600 --retries 5

COPY . .

EXPOSE 8080

CMD ["python", "main.py"]


