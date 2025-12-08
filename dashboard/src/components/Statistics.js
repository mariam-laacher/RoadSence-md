import React, { useEffect, useState } from 'react';
import { Bar, Doughnut } from 'react-chartjs-2';
import axios from 'axios';
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  BarElement,
  ArcElement,
  Title,
  Tooltip,
  Legend,
} from 'chart.js';

ChartJS.register(
  CategoryScale,
  LinearScale,
  BarElement,
  ArcElement,
  Title,
  Tooltip,
  Legend
);

function Statistics() {
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchStatistics();
  }, []);

  const fetchStatistics = async () => {
    try {
      const res = await axios.get(`${process.env.REACT_APP_API_PRIORISATION || 'http://localhost:8085'}/priority/statistics`);
      setStats(res.data);
      setLoading(false);
    } catch (error) {
      console.error('Error fetching statistics:', error);
      setLoading(false);
    }
  };

  if (loading) {
    return <div className="card">Chargement des statistiques...</div>;
  }

  if (!stats) {
    return <div className="card">Aucune donnée disponible</div>;
  }

  const severityData = {
    labels: ['Critique', 'Élevé', 'Moyen', 'Faible'],
    datasets: [{
      label: 'Nombre de détections',
      data: [
        stats.critical_count,
        stats.high_count,
        stats.medium_count,
        stats.low_count
      ],
      backgroundColor: [
        '#e74c3c',
        '#f39c12',
        '#f1c40f',
        '#27ae60'
      ]
    }]
  };

  return (
    <div>
      <div className="stats-grid">
        <div className="stat-card">
          <div className="stat-label">Total Segments</div>
          <div className="stat-value">{stats.total_segments}</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Total Détections</div>
          <div className="stat-value">{stats.total_detections}</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Gravité Moyenne</div>
          <div className="stat-value">{stats.avg_severity.toFixed(2)}</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Gravité Max</div>
          <div className="stat-value">{stats.max_severity.toFixed(2)}</div>
        </div>
      </div>
      <div className="card">
        <h2 className="card-title">Répartition par Niveau de Risque</h2>
        <div style={{ maxWidth: '400px', margin: '0 auto' }}>
          <Doughnut data={severityData} />
        </div>
      </div>
    </div>
  );
}

export default Statistics;



