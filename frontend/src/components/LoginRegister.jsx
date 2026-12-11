import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { authApi, authStorage, errorMessage } from '../services/api';
import Brand from './Brand';

const PASSWORD_RULE = /^(?=.*[A-Z])(?=.*\d).{8,}$/;

export default function LoginRegister({ onLogin }) {
  const navigate = useNavigate();
  const [mode, setMode] = useState('login');
  const [form, setForm] = useState({ name: '', email: '', password: '', role: 'loan_officer' });
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);

  const update = (field) => (e) => setForm({ ...form, [field]: e.target.value });
  const switchMode = (next) => { setMode(next); setError(''); setNotice(''); };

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
        setNotice('Account created. Sign in to continue.');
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

  const isLogin = mode === 'login';

  return (
    <div className="auth-page">
      <div className="auth-card">
        <Brand />
        <h1>{isLogin ? 'Welcome back' : 'Create your account'}</h1>
        <p className="lead">{isLogin ? 'Sign in to manage loan applications.' : 'Get started in under a minute.'}</p>
        <div className="card">
          <form onSubmit={submit} className="form">
            <div className="segmented">
              <button type="button" className={isLogin ? 'active' : ''} onClick={() => switchMode('login')}>Sign in</button>
              <button type="button" className={!isLogin ? 'active' : ''} onClick={() => switchMode('register')}>Register</button>
            </div>
            {!isLogin && (
              <label className="field"><span>Full name</span>
                <input value={form.name} onChange={update('name')} required maxLength={100} placeholder="Jane Doe" />
              </label>
            )}
            <label className="field"><span>Email</span>
              <input type="email" value={form.email} onChange={update('email')} required placeholder="you@company.com" />
            </label>
            <label className="field"><span>Password</span>
              <input type="password" value={form.password} onChange={update('password')} required placeholder="••••••••" />
            </label>
            {!isLogin && (
              <label className="field"><span>Role</span>
                <select value={form.role} onChange={update('role')}>
                  <option value="loan_officer">Loan Officer</option>
                  <option value="manager">Manager</option>
                  <option value="applicant">Applicant</option>
                </select>
              </label>
            )}
            {error && <div className="alert error">{error}</div>}
            {notice && <div className="alert success">{notice}</div>}
            <button className="primary block" disabled={busy}>
              {busy ? 'Please wait…' : isLogin ? 'Sign in' : 'Create account'}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
