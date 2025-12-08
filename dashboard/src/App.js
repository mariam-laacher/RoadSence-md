import React, { useState, useEffect } from 'react';
import { BrowserRouter as Router, Routes, Route, Link } from 'react-router-dom';
import MapView from './components/MapView';
import Statistics from './components/Statistics';
import PriorityList from './components/PriorityList';
import VideoUpload from './components/VideoUpload';
import './App.css';

function App() {
  return (
    <Router>
      <div className="App">
        <nav className="navbar">
          <div className="nav-container">
            <h1 className="nav-title">RoadSense</h1>
            <div className="nav-links">
              <Link to="/" className="nav-link">Carte</Link>
              <Link to="/statistics" className="nav-link">Statistiques</Link>
              <Link to="/priority" className="nav-link">Priorités</Link>
              <Link to="/upload" className="nav-link">Upload</Link>
            </div>
          </div>
        </nav>
        <main className="main-content">
          <Routes>
            <Route path="/" element={<MapView />} />
            <Route path="/statistics" element={<Statistics />} />
            <Route path="/priority" element={<PriorityList />} />
            <Route path="/upload" element={<VideoUpload />} />
          </Routes>
        </main>
      </div>
    </Router>
  );
}

export default App;



