import { useState } from 'react';
import { NavLink, Navigate, Route, Routes, useNavigate } from 'react-router-dom';
import { authStorage } from './services/api';
import { label } from './constants';
import LoginRegister from './components/LoginRegister';
import ApplicationList from './components/ApplicationList';
import ApplicationForm from './components/ApplicationForm';
import ApplicationDetail from './components/ApplicationDetail';
import Dashboard from './components/Dashboard';
import Brand from './components/Brand';

function RequireAuth({ user, children }) {
  return user ? children : <Navigate to="/login" replace />;
}

const initials = (name = '') =>
  name.split(/\s+/).filter(Boolean).slice(0, 2).map((part) => part[0].toUpperCase()).join('') || '?';

export default function App() {
  const navigate = useNavigate();
  const [user, setUser] = useState(() => (authStorage.getToken() ? authStorage.getUser() : null));

  const logout = () => {
    authStorage.clear();
    setUser(null);
    navigate('/login');
  };

  if (!user) {
    return (
      <Routes>
        <Route path="/login" element={<LoginRegister onLogin={setUser} />} />
        <Route path="*" element={<Navigate to="/login" replace />} />
      </Routes>
    );
  }

  return (
    <>
      <header className="topbar">
        <Brand />
        <nav className="nav">
          <NavLink to="/applications" end>Applications</NavLink>
          <NavLink to="/applications/new">New application</NavLink>
          <NavLink to="/dashboard">Dashboard</NavLink>
        </nav>
        <div className="user-menu">
          <span className="avatar">{initials(user.name)}</span>
          <span className="user-meta">
            <span>{user.name}</span>
            <span className="small">{label(user.role)}</span>
          </span>
          <button className="ghost btn-sm" onClick={logout}>Log out</button>
        </div>
      </header>
      <main className="container">
        <Routes>
          <Route path="/applications" element={<RequireAuth user={user}><ApplicationList /></RequireAuth>} />
          <Route path="/applications/new" element={<RequireAuth user={user}><ApplicationForm /></RequireAuth>} />
          <Route path="/applications/:id" element={<RequireAuth user={user}><ApplicationDetail /></RequireAuth>} />
          <Route path="/dashboard" element={<RequireAuth user={user}><Dashboard /></RequireAuth>} />
          <Route path="*" element={<Navigate to="/applications" replace />} />
        </Routes>
      </main>
    </>
  );
}
