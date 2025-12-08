FROM python:3.10-slim

WORKDIR /app

# Installer outils nécessaires pour XGBoost
RUN apt-get update && apt-get install -y \
    build-essential \
    cmake \
    git \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .

RUN pip install --upgrade pip

# Installer les requirements SANS xgboost avec timeouts
RUN pip install --no-cache-dir --timeout 1000 --retries 5 \
    fastapi==0.104.1 \
    uvicorn==0.24.0 \
    pydantic==2.5.0 \
    psycopg2-binary==2.9.9

RUN pip install --no-cache-dir --timeout 1000 --retries 5 \
    numpy==1.24.3

RUN pip install --no-cache-dir --timeout 1000 --retries 5 \
    scikit-learn==1.3.2 \
    pandas==2.1.3

# Installer xgboost séparément
RUN pip install --no-cache-dir xgboost==2.0.3 --timeout 600 --retries 20

COPY . .

EXPOSE 8080

CMD ["python", "main.py"]

