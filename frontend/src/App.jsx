import { useState } from 'react';
import { NavLink, Navigate, Route, Routes, useNavigate } from 'react-router-dom';
import { authStorage } from './services/api';
import { label } from './constants';
import LoginRegister from './components/LoginRegister';
import ApplicationList from './components/ApplicationList';
import ApplicationForm from './components/ApplicationForm';
import ApplicationDetail from './components/ApplicationDetail';
import Dashboard from './components/Dashboard';

function RequireAuth({ user, children }) {
  return user ? children : <Navigate to="/login" replace />;
}

export default function App() {
  const navigate = useNavigate();
  const [user, setUser] = useState(() => (authStorage.getToken() ? authStorage.getUser() : null));

  const logout = () => {
    authStorage.clear();
    setUser(null);
    navigate('/login');
  };

  return (
    <div className="app">
      {user && (
        <header className="topbar">
          <span className="brand">🏦 Loan Management</span>
          <nav>
            <NavLink to="/applications" end>Applications</NavLink>
            <NavLink to="/applications/new">New application</NavLink>
            <NavLink to="/dashboard">Dashboard</NavLink>
          </nav>
          <span className="user">
            {user.name} · {label(user.role)}
            <button className="link" onClick={logout}>Log out</button>
          </span>
        </header>
      )}
      <main className="container">
        <Routes>
          <Route path="/login" element={user ? <Navigate to="/applications" replace /> : <LoginRegister onLogin={setUser} />} />
          <Route path="/applications" element={<RequireAuth user={user}><ApplicationList /></RequireAuth>} />
          <Route path="/applications/new" element={<RequireAuth user={user}><ApplicationForm /></RequireAuth>} />
          <Route path="/applications/:id" element={<RequireAuth user={user}><ApplicationDetail /></RequireAuth>} />
          <Route path="/dashboard" element={<RequireAuth user={user}><Dashboard /></RequireAuth>} />
          <Route path="*" element={<Navigate to={user ? '/applications' : '/login'} replace />} />
        </Routes>
      </main>
    </div>
  );
}
