import React, { useEffect, useState } from 'react';
import axios from 'axios';

function PriorityList() {
  const [priorities, setPriorities] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchPriorities();
  }, []);

  const fetchPriorities = async () => {
    try {
      const res = await axios.get(`${process.env.REACT_APP_API_PRIORISATION || 'http://localhost:8085'}/priority/list`);
      setPriorities(res.data.segments || []);
      setLoading(false);
    } catch (error) {
      console.error('Error fetching priorities:', error);
      setLoading(false);
    }
  };

  const getRiskColor = (severity) => {
    if (severity >= 8) return '#e74c3c';
    if (severity >= 6) return '#f39c12';
    if (severity >= 4) return '#f1c40f';
    return '#27ae60';
  };

  if (loading) {
    return <div className="card">Chargement de la liste de priorisation...</div>;
  }

  return (
    <div className="card">
      <h2 className="card-title">Liste de Priorisation des Interventions</h2>
      <table className="table">
        <thead>
          <tr>
            <th>Rang</th>
            <th>Segment ID</th>
            <th>Route</th>
            <th>Type</th>
            <th>Nb Défauts</th>
            <th>Gravité Moy</th>
            <th>Gravité Max</th>
            <th>Score Priorité</th>
          </tr>
        </thead>
        <tbody>
          {priorities.map((item) => (
            <tr key={item.segment_id}>
              <td>{item.rank}</td>
              <td>{item.segment_id}</td>
              <td>{item.road_name || 'N/A'}</td>
              <td>{item.road_type || 'N/A'}</td>
              <td>{item.defect_count}</td>
              <td>{item.avg_severity.toFixed(2)}</td>
              <td>
                <span style={{ color: getRiskColor(item.max_severity) }}>
                  {item.max_severity.toFixed(2)}
                </span>
              </td>
              <td>
                <strong>{item.priority_score.toFixed(2)}</strong>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {priorities.length === 0 && (
        <p style={{ textAlign: 'center', padding: '2rem' }}>
          Aucune donnée de priorisation disponible
        </p>
      )}
    </div>
  );
}

export default PriorityList;



