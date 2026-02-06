import React from 'react';
import { BrowserRouter as Router, Routes, Route } from 'react-router-dom';
import Home from './pages/Home';
import CameraTest from './pages/CameraTest';

function App() {
  return (
    <Router>
      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/camera-test" element={<CameraTest />} />
      </Routes>
    </Router>
  );
}

export default App;
