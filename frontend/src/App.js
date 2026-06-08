import React, { useState, useEffect } from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import LoginPage from './pages/LoginPage';
import DashboardPage from './pages/DashboardPage';
import HospitalDetails from './pages/HospitalDetails';

function App() {
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [isLoading, setIsLoading] = useState(true);

  // Auto-login on app load
  useEffect(() => {
    const autoLogin = async () => {
      try {
        // Check if already logged in
        const existingUser = localStorage.getItem('username');
        if (existingUser) {
          setIsAuthenticated(true);
          setIsLoading(false);
          return;
        }

        // Auto-login with default user
        const response = await fetch('/default-user', {
          method: 'GET',
          headers: { 'Content-Type': 'application/json' }
        });
        
        if (response.ok) {
          const data = await response.json();
          localStorage.setItem('username', data.username);
          localStorage.setItem('role', data.role);
          setIsAuthenticated(true);
          console.log('✅ Auto-logged in as:', data.username);
        }
      } catch (error) {
        console.warn('Auto-login failed:', error);
        // Still allow access to dashboard
        localStorage.setItem('username', 'admin');
        localStorage.setItem('role', 'admin');
        setIsAuthenticated(true);
      } finally {
        setIsLoading(false);
      }
    };

    autoLogin();
  }, []);

  if (isLoading) {
    return (
      <div style={{ 
        display: 'flex', 
        alignItems: 'center', 
        justifyContent: 'center', 
        height: '100vh',
        backgroundColor: '#f5f5f5',
        fontSize: '18px'
      }}>
        Loading...
      </div>
    );
  }

  return (
    <BrowserRouter>
      <Routes>
        <Route 
          path="/login" 
          element={<LoginPage onLogin={() => setIsAuthenticated(true)} />} 
        />
        <Route 
          path="/hospital-details" 
          element={isAuthenticated ? <HospitalDetails /> : <Navigate to="/login" />} 
        />
        <Route 
          path="/" 
          element={isAuthenticated ? <DashboardPage />: <Navigate to="/login" />} 
        />
      </Routes>
    </BrowserRouter>
  );
}

export default App;