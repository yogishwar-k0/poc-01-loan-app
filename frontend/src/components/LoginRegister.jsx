import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowRight, Check, FileCheck2, History, ShieldCheck } from 'lucide-react';
import { authApi, authStorage, errorMessage } from '../services/api';
import Brand from './Brand';
import { Alert, Field } from './ui';

const PASSWORD_CHECKS = [
  { test: (p) => p.length >= 8, text: '8+ characters' },
  { test: (p) => /[A-Z]/.test(p), text: 'One uppercase letter' },
  { test: (p) => /\d/.test(p), text: 'One digit' },
];

const HIGHLIGHTS = [
  { icon: FileCheck2, title: 'Every application in one place', text: 'Personal, home and auto loans, from submission to disbursement.' },
  { icon: History, title: 'A complete audit trail', text: 'Each status change is recorded with who made it, when and why.' },
  { icon: ShieldCheck, title: 'Role-based access', text: 'Officers review, managers disburse. Applicants see only their own data.' },
];

export default function LoginRegister({ onLogin }) {
  const navigate = useNavigate();
  const [mode, setMode] = useState('login');
  const [form, setForm] = useState({ name: '', email: '', password: '', role: 'loan_officer' });
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);

  const update = (field) => (e) => setForm({ ...form, [field]: e.target.value });
  const switchMode = (next) => { setMode(next); setError(''); setNotice(''); };
  const isLogin = mode === 'login';

  const submit = async (e) => {
    e.preventDefault();
    setError('');
    setNotice('');
    if (!isLogin && !PASSWORD_CHECKS.every((c) => c.test(form.password))) {
      setError('Password needs at least 8 characters, one uppercase letter and one digit.');
      return;
    }
    setBusy(true);
    try {
      if (!isLogin) {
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

  return (
    <div className="auth">
      <aside className="auth-aside">
        <Brand inverse />
        <div className="auth-statement">
          <h2>Lending operations, kept calm and accountable.</h2>
          <ul>
            {HIGHLIGHTS.map(({ icon: Icon, title, text }) => (
              <li key={title}>
                <Icon size={18} strokeWidth={1.75} aria-hidden />
                <div><strong>{title}</strong><span>{text}</span></div>
              </li>
            ))}
          </ul>
        </div>
        <p className="auth-footnote">Sessions expire after 24 hours.</p>
      </aside>

      <section className="auth-main">
        <div className="auth-form">
          <div className="auth-mobile-brand"><Brand /></div>
          <h1>{isLogin ? 'Sign in' : 'Create an account'}</h1>
          <p className="page-description">
            {isLogin ? 'Use your work email to continue.' : 'Set up access for a loan officer, manager or applicant.'}
          </p>

          <div className="segmented" role="tablist">
            <button type="button" role="tab" aria-selected={isLogin} className={isLogin ? 'active' : ''} onClick={() => switchMode('login')}>Sign in</button>
            <button type="button" role="tab" aria-selected={!isLogin} className={!isLogin ? 'active' : ''} onClick={() => switchMode('register')}>Register</button>
          </div>

          <form onSubmit={submit} className="form">
            {!isLogin && (
              <Field label="Full name">
                <input value={form.name} onChange={update('name')} required maxLength={100} autoComplete="name" />
              </Field>
            )}
            <Field label="Email">
              <input type="email" value={form.email} onChange={update('email')} required autoComplete="email" placeholder="name@bank.com" />
            </Field>
            <Field label="Password">
              <input type="password" value={form.password} onChange={update('password')} required
                autoComplete={isLogin ? 'current-password' : 'new-password'} />
            </Field>
            {!isLogin && (
              <>
                <ul className="password-checks" aria-label="Password requirements">
                  {PASSWORD_CHECKS.map((c) => {
                    const ok = c.test(form.password);
                    return (
                      <li key={c.text} className={ok ? 'ok' : ''}>
                        <Check size={13} strokeWidth={2.5} aria-hidden />{c.text}
                      </li>
                    );
                  })}
                </ul>
                <Field label="Role">
                  <select value={form.role} onChange={update('role')}>
                    <option value="loan_officer">Loan officer</option>
                    <option value="manager">Branch manager</option>
                    <option value="applicant">Applicant</option>
                  </select>
                </Field>
              </>
            )}
            {error && <Alert>{error}</Alert>}
            {notice && <Alert tone="success">{notice}</Alert>}
            <button className="primary block lg" disabled={busy}>
              {busy ? 'Please wait…' : isLogin ? 'Sign in' : 'Create account'}
              {!busy && <ArrowRight size={16} strokeWidth={2} aria-hidden />}
            </button>
          </form>
        </div>
      </section>
    </div>
  );
}
