import { Injectable } from '@nestjs/common';
import { Pool } from 'pg';

@Injectable()
export class PriorisationService {
  private pool: Pool;

  constructor() {
    this.pool = new Pool({
      host: process.env.POSTGRES_HOST || 'postgres',
      database: process.env.POSTGRES_DB || 'roadsense',
      user: process.env.POSTGRES_USER || 'roadsense',
      password: process.env.POSTGRES_PASSWORD || 'roadsense',
      port: 5432,
    });
  }

  async getPrioritizedSegments() {
    const query = `
      WITH segment_scores AS (
        SELECT 
          gd.segment_id,
          rs.road_name,
          rs.road_type,
          COUNT(DISTINCT gd.detection_id) as defect_count,
          AVG(ss.severity_score) as avg_severity,
          MAX(ss.severity_score) as max_severity,
          SUM(CASE WHEN ss.risk_level = 'critical' THEN 1 ELSE 0 END) as critical_count,
          SUM(CASE WHEN ss.risk_level = 'high' THEN 1 ELSE 0 END) as high_count,
          ST_AsGeoJSON(rs.geometry) as geometry
        FROM georeferenced_detections gd
        JOIN detections d ON gd.detection_id = d.id
        JOIN severity_scores ss ON d.id = ss.detection_id
        LEFT JOIN road_segments rs ON gd.segment_id = rs.segment_id
        WHERE gd.segment_id IS NOT NULL
        GROUP BY gd.segment_id, rs.road_name, rs.road_type, rs.geometry
      ),
      prioritized AS (
        SELECT 
          segment_id,
          road_name,
          road_type,
          defect_count,
          avg_severity,
          max_severity,
          critical_count,
          high_count,
          geometry,
          (max_severity * 0.4 + avg_severity * 0.3 + critical_count * 2.0 + high_count * 1.0 + defect_count * 0.1) as priority_score
        FROM segment_scores
      )
      SELECT 
        segment_id,
        road_name,
        road_type,
        defect_count,
        avg_severity,
        max_severity,
        critical_count,
        high_count,
        priority_score,
        geometry
      FROM prioritized
      ORDER BY priority_score DESC
      LIMIT 100
    `;

    const result = await this.pool.query(query);
    return result.rows.map(row => ({
      segment_id: row.segment_id,
      road_name: row.road_name,
      road_type: row.road_type,
      defect_count: parseInt(row.defect_count),
      avg_severity: parseFloat(row.avg_severity),
      max_severity: parseFloat(row.max_severity),
      critical_count: parseInt(row.critical_count),
      high_count: parseInt(row.high_count),
      priority_score: parseFloat(row.priority_score),
      geometry: row.geometry ? JSON.parse(row.geometry) : null,
    }));
  }

  async getPriorityList(filters?: { minSeverity?: number; roadType?: string }) {
    let query = `
      WITH segment_scores AS (
        SELECT 
          gd.segment_id,
          rs.road_name,
          rs.road_type,
          COUNT(DISTINCT gd.detection_id) as defect_count,
          AVG(ss.severity_score) as avg_severity,
          MAX(ss.severity_score) as max_severity,
          SUM(CASE WHEN ss.risk_level = 'critical' THEN 1 ELSE 0 END) as critical_count,
          SUM(CASE WHEN ss.risk_level = 'high' THEN 1 ELSE 0 END) as high_count,
          ST_AsGeoJSON(rs.geometry) as geometry
        FROM georeferenced_detections gd
        JOIN detections d ON gd.detection_id = d.id
        JOIN severity_scores ss ON d.id = ss.detection_id
        LEFT JOIN road_segments rs ON gd.segment_id = rs.segment_id
        WHERE gd.segment_id IS NOT NULL
    `;

    const params: any[] = [];
    if (filters?.roadType) {
      query += ` AND rs.road_type = $1`;
      params.push(filters.roadType);
    }

    query += `
        GROUP BY gd.segment_id, rs.road_name, rs.road_type, rs.geometry
      ),
      prioritized AS (
        SELECT 
          segment_id,
          road_name,
          road_type,
          defect_count,
          avg_severity,
          max_severity,
          critical_count,
          high_count,
          geometry,
          (max_severity * 0.4 + avg_severity * 0.3 + critical_count * 2.0 + high_count * 1.0 + defect_count * 0.1) as priority_score
        FROM segment_scores
    `;

    if (filters?.minSeverity) {
      const paramIndex = params.length + 1;
      query += ` WHERE max_severity >= $${paramIndex}`;
      params.push(filters.minSeverity);
    }

    query += `
      )
      SELECT 
        segment_id,
        road_name,
        road_type,
        defect_count,
        avg_severity,
        max_severity,
        critical_count,
        high_count,
        priority_score,
        geometry
      FROM prioritized
      ORDER BY priority_score DESC
    `;

    const result = await this.pool.query(query, params);
    return result.rows.map((row, index) => ({
      rank: index + 1,
      segment_id: row.segment_id,
      road_name: row.road_name,
      road_type: row.road_type,
      defect_count: parseInt(row.defect_count),
      avg_severity: parseFloat(row.avg_severity),
      max_severity: parseFloat(row.max_severity),
      critical_count: parseInt(row.critical_count),
      high_count: parseInt(row.high_count),
      priority_score: parseFloat(row.priority_score),
      geometry: row.geometry ? JSON.parse(row.geometry) : null,
    }));
  }

  async getStatistics() {
    const query = `
      SELECT 
        COUNT(DISTINCT gd.segment_id) as total_segments,
        COUNT(DISTINCT gd.detection_id) as total_detections,
        AVG(ss.severity_score) as avg_severity,
        MAX(ss.severity_score) as max_severity,
        SUM(CASE WHEN ss.risk_level = 'critical' THEN 1 ELSE 0 END) as critical_count,
        SUM(CASE WHEN ss.risk_level = 'high' THEN 1 ELSE 0 END) as high_count,
        SUM(CASE WHEN ss.risk_level = 'medium' THEN 1 ELSE 0 END) as medium_count,
        SUM(CASE WHEN ss.risk_level = 'low' THEN 1 ELSE 0 END) as low_count
      FROM georeferenced_detections gd
      JOIN detections d ON gd.detection_id = d.id
      JOIN severity_scores ss ON d.id = ss.detection_id
      WHERE gd.segment_id IS NOT NULL
    `;

    const result = await this.pool.query(query);
    const row = result.rows[0];

    return {
      total_segments: parseInt(row.total_segments) || 0,
      total_detections: parseInt(row.total_detections) || 0,
      avg_severity: parseFloat(row.avg_severity) || 0,
      max_severity: parseFloat(row.max_severity) || 0,
      critical_count: parseInt(row.critical_count) || 0,
      high_count: parseInt(row.high_count) || 0,
      medium_count: parseInt(row.medium_count) || 0,
      low_count: parseInt(row.low_count) || 0,
    };
  }
}



