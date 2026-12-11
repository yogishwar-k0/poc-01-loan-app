import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { authApi, authStorage, errorMessage } from '../services/api';

const PASSWORD_RULE = /^(?=.*[A-Z])(?=.*\d).{8,}$/;

export default function LoginRegister({ onLogin }) {
  const navigate = useNavigate();
  const [mode, setMode] = useState('login');
  const [form, setForm] = useState({ name: '', email: '', password: '', role: 'loan_officer' });
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);

  const update = (field) => (e) => setForm({ ...form, [field]: e.target.value });

  const submit = async (e) => {
    e.preventDefault();
    setError('');
    setNotice('');
    if (mode === 'register' && !PASSWORD_RULE.test(form.password)) {
      setError('Password needs at least 8 characters, one uppercase letter and one digit.');
      return;
    }
    setBusy(true);
    try {
      if (mode === 'register') {
        await authApi.register(form);
        setMode('login');
        setNotice('Account created — please log in.');
      } else {
        const data = await authApi.login(form.email, form.password);
        authStorage.save(data.access_token, data.user);
        onLogin(data.user);
        navigate('/applications');
      }
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="auth-card card">
      <h1>Loan Application Management</h1>
      <div className="tabs">
        {['login', 'register'].map((m) => (
          <button
            key={m}
            type="button"
            className={mode === m ? 'tab active' : 'tab'}
            onClick={() => { setMode(m); setError(''); setNotice(''); }}
          >
            {m === 'login' ? 'Login' : 'Register'}
          </button>
        ))}
      </div>
      <form onSubmit={submit} className="form">
        {mode === 'register' && (
          <label>Full name
            <input value={form.name} onChange={update('name')} required maxLength={100} />
          </label>
        )}
        <label>Email
          <input type="email" value={form.email} onChange={update('email')} required />
        </label>
        <label>Password
          <input type="password" value={form.password} onChange={update('password')} required />
        </label>
        {mode === 'register' && (
          <label>Role
            <select value={form.role} onChange={update('role')}>
              <option value="loan_officer">Loan Officer</option>
              <option value="manager">Manager</option>
              <option value="applicant">Applicant</option>
            </select>
          </label>
        )}
        {error && <div className="alert error">{error}</div>}
        {notice && <div className="alert success">{notice}</div>}
        <button className="primary" disabled={busy}>
          {busy ? 'Please wait…' : mode === 'login' ? 'Login' : 'Create account'}
        </button>
      </form>
    </div>
  );
}
