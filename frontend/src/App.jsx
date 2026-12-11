import { useState } from 'react';
import { NavLink, Navigate, Route, Routes, useNavigate } from 'react-router-dom';
import { FilePlus2, Files, LayoutDashboard, LogOut } from 'lucide-react';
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

const NAV = [
  { to: '/dashboard', label: 'Overview', icon: LayoutDashboard },
  { to: '/applications', label: 'Applications', icon: Files, end: true },
  { to: '/applications/new', label: 'New application', icon: FilePlus2 },
];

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
    <div className="shell">
      <aside className="sidebar">
        <Brand />
        <nav className="nav" aria-label="Main">
          {NAV.map(({ to, label: text, icon: Icon, end }) => (
            <NavLink key={to} to={to} end={end}>
              <Icon size={17} strokeWidth={1.75} aria-hidden />
              <span>{text}</span>
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-user">
          <span className="avatar" aria-hidden>{initials(user.name)}</span>
          <span className="user-meta">
            <span className="user-name">{user.name}</span>
            <span className="user-role">{label(user.role)}</span>
          </span>
          <button className="icon-button" onClick={logout} title="Log out" aria-label="Log out">
            <LogOut size={16} strokeWidth={1.75} />
          </button>
        </div>
      </aside>
      <main className="main">
        <div className="container">
          <Routes>
            <Route path="/applications" element={<RequireAuth user={user}><ApplicationList /></RequireAuth>} />
            <Route path="/applications/new" element={<RequireAuth user={user}><ApplicationForm /></RequireAuth>} />
            <Route path="/applications/:id" element={<RequireAuth user={user}><ApplicationDetail /></RequireAuth>} />
            <Route path="/dashboard" element={<RequireAuth user={user}><Dashboard /></RequireAuth>} />
            <Route path="*" element={<Navigate to="/applications" replace />} />
          </Routes>
        </div>
      </main>
    </div>
  );
}
