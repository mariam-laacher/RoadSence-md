
# RoadSense-MS - Analyse Automatique des Routes

Système de microservices pour l'analyse automatique des routes à partir de vidéos.

## Architecture

- **IngestionVideo** (Go) - Port 8081 - Extraction de frames et métadonnées GPS
- **DetectionFissures** (Python) - Port 8082 - Détection des défauts avec YOLOv8
- **GeoRef** (Python) - Port 8083 - Géoréférencement des détections
- **ScoreGravite** (Python) - Port 8084 - Calcul des scores de gravité
- **Priorisation** (Node.js/NestJS) - Port 8085 - Priorisation des interventions
- **ExportSIG** (Python) - Port 8086 - Export vers formats SIG (GeoJSON, WMS, WFS)
- **Dashboard** (React.js) - Port 3000 - Interface web de visualisation

## Démarrage

```bash
docker-compose up --build
```

## Services

- MinIO: http://localhost:9001 (Console: minioadmin/minioadmin)
- PostgreSQL: localhost:5432 (roadsense/roadsense)
- Dashboard: http://localhost:3000

## APIs

- IngestionVideo: http://localhost:8081/video/upload
- DetectionFissures: http://localhost:8082/detect
- GeoRef: http://localhost:8083/georef
- ScoreGravite: http://localhost:8084/severity/compute
- Priorisation: http://localhost:8085/priority/list
- ExportSIG: http://localhost:8086/export/map

