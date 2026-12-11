import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ArrowLeft, Car, Home, UserPlus, Wallet } from 'lucide-react';
import { applicantsApi, applicationsApi, errorMessage } from '../services/api';
import {
  AMOUNT_MAX, AMOUNT_MIN, EMPLOYMENT_STATUSES, LOAN_TYPES, REQUIRED_DOCS, TENURE_MAX, TENURE_MIN,
  amountInWords, formatINR, formatTenure, label,
} from '../constants';
import StatusBadge from './StatusBadge';
import { Alert, Field, PageHeader } from './ui';

const LOAN_TYPE_META = {
  personal: { icon: Wallet, text: 'Unsecured, up to 60 months' },
  home: { icon: Home, text: 'Property-backed, up to 30 years' },
  auto: { icon: Car, text: 'Vehicle finance, up to 84 months' },
};

const EMPTY_APPLICATION = { applicant_id: '', loan_type: 'personal', amount_requested: '', tenure_months: '', purpose: '' };
const EMPTY_APPLICANT = {
  name: '', email: '', phone: '', credit_score: '', annual_income: '', employment_status: 'salaried',
};

function validate(form) {
  const errors = {};
  const amount = Number(form.amount_requested);
  const tenure = Number(form.tenure_months);
  if (!form.applicant_id) errors.applicant_id = 'Select an applicant.';
  if (!form.amount_requested || amount < AMOUNT_MIN || amount > AMOUNT_MAX) {
    errors.amount_requested = 'Enter an amount between ₹10,000 and ₹1,00,00,000.';
  }
  if (!form.tenure_months || !Number.isInteger(tenure) || tenure < TENURE_MIN || tenure > TENURE_MAX) {
    errors.tenure_months = 'Enter a whole number of months between 6 and 360.';
  }
  if (!form.purpose.trim()) errors.purpose = 'Purpose is required.';
  return errors;
}

function NewApplicantPanel({ onCreated, onCancel }) {
  const [form, setForm] = useState(EMPTY_APPLICANT);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const update = (field) => (e) => setForm({ ...form, [field]: e.target.value });

  // Not a <form>: it sits inside the application form, and nested forms are invalid HTML.
  const save = async () => {
    setError('');
    if (!form.name.trim() || !form.email.trim() || !form.phone.trim() || !form.annual_income) {
      setError('Name, email, phone and annual income are required.');
      return;
    }
    setBusy(true);
    try {
      const created = await applicantsApi.create({
        ...form,
        credit_score: form.credit_score ? Number(form.credit_score) : null,
        annual_income: Number(form.annual_income),
      });
      onCreated(created);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  // Enter inside this panel saves the applicant instead of submitting the outer form.
  const onKeyDown = (e) => {
    if (e.key === 'Enter' && e.target.tagName === 'INPUT') {
      e.preventDefault();
      save();
    }
  };

  return (
    <div className="inset-panel" onKeyDown={onKeyDown}>
      <div className="inset-header">
        <h3>New applicant</h3>
        <p className="muted small">They will be selected for this application once saved.</p>
      </div>
      <div className="form-grid">
        <Field label="Full name"><input value={form.name} onChange={update('name')} maxLength={100} /></Field>
        <Field label="Email"><input type="email" value={form.email} onChange={update('email')} /></Field>
        <Field label="Phone"><input value={form.phone} onChange={update('phone')} minLength={7} maxLength={15} inputMode="tel" /></Field>
        <Field label="Employment">
          <select value={form.employment_status} onChange={update('employment_status')}>
            {EMPLOYMENT_STATUSES.map((s) => <option key={s} value={s}>{label(s)}</option>)}
          </select>
        </Field>
        <Field label="Annual income">
          <div className="input-affix"><span>₹</span>
            <input type="number" min={1} value={form.annual_income} onChange={update('annual_income')} />
          </div>
        </Field>
        <Field label="Credit score" hint="Optional, 300–900">
          <input type="number" min={300} max={900} value={form.credit_score} onChange={update('credit_score')} />
        </Field>
      </div>
      {error && <Alert>{error}</Alert>}
      <div className="form-actions">
        <button type="button" className="ghost" onClick={onCancel}>Cancel</button>
        <button type="button" disabled={busy} onClick={save}>{busy ? 'Saving…' : 'Save applicant'}</button>
      </div>
    </div>
  );
}

export default function ApplicationForm() {
  const navigate = useNavigate();
  const [applicants, setApplicants] = useState([]);
  const [form, setForm] = useState(EMPTY_APPLICATION);
  const [errors, setErrors] = useState({});
  const [serverError, setServerError] = useState('');
  const [showApplicantForm, setShowApplicantForm] = useState(false);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    applicantsApi
      .list({ limit: 100 })
      .then((data) => setApplicants(data.items))
      .catch((err) => setServerError(errorMessage(err)));
  }, []);

  const update = (field) => (e) => setForm({ ...form, [field]: e.target.value });

  const onApplicantCreated = (created) => {
    setApplicants([created, ...applicants]);
    setForm({ ...form, applicant_id: String(created.id) });
    setErrors({ ...errors, applicant_id: undefined });
    setShowApplicantForm(false);
  };

  const submit = async (e) => {
    e.preventDefault();
    setServerError('');
    const found = validate(form);
    setErrors(found);
    if (Object.keys(found).length) return;
    setBusy(true);
    try {
      const created = await applicationsApi.create({
        applicant_id: Number(form.applicant_id),
        loan_type: form.loan_type,
        amount_requested: Number(form.amount_requested),
        tenure_months: Number(form.tenure_months),
        purpose: form.purpose.trim(),
      });
      navigate(`/applications/${created.id}`);
    } catch (err) {
      setServerError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const amount = Number(form.amount_requested) || 0;
  const applicant = applicants.find((a) => String(a.id) === form.applicant_id);

  return (
    <>
      <Link to="/applications" className="back-link"><ArrowLeft size={15} aria-hidden />Applications</Link>
      <PageHeader title="New application" description="Capture the loan request. It enters the pipeline as Submitted." />

      <form onSubmit={submit} noValidate className="layout-form">
        <div className="card">
          <section className="form-section">
            <div className="section-head"><h2>Applicant</h2><p>Who is borrowing.</p></div>
            <div className="section-body">
              <Field label="Applicant" error={errors.applicant_id}>
                <div className="input-row">
                  <select value={form.applicant_id} onChange={update('applicant_id')} className={errors.applicant_id ? 'invalid' : ''}>
                    <option value="">Select an applicant…</option>
                    {applicants.map((a) => <option key={a.id} value={a.id}>{a.name} · {a.email}</option>)}
                  </select>
                  {!showApplicantForm && (
                    <button type="button" onClick={() => setShowApplicantForm(true)}>
                      <UserPlus size={15} strokeWidth={1.75} aria-hidden />New
                    </button>
                  )}
                </div>
              </Field>
              {showApplicantForm && (
                <NewApplicantPanel onCreated={onApplicantCreated} onCancel={() => setShowApplicantForm(false)} />
              )}
            </div>
          </section>

          <section className="form-section">
            <div className="section-head"><h2>Loan</h2><p>Product, amount and repayment term.</p></div>
            <div className="section-body">
              <div className="choice-grid" role="radiogroup" aria-label="Loan type">
                {LOAN_TYPES.map((t) => {
                  const { icon: Icon, text } = LOAN_TYPE_META[t];
                  const active = form.loan_type === t;
                  return (
                    <button key={t} type="button" role="radio" aria-checked={active}
                      className={`choice${active ? ' active' : ''}`} onClick={() => setForm({ ...form, loan_type: t })}>
                      <Icon size={18} strokeWidth={1.75} aria-hidden />
                      <strong>{label(t)} loan</strong>
                      <span>{text}</span>
                    </button>
                  );
                })}
              </div>
              <div className="form-grid">
                <Field label="Amount requested" error={errors.amount_requested}
                  hint={amount ? `${formatINR(amount)} · ${amountInWords(amount)}` : '₹10,000 to ₹1 crore'}>
                  <div className={`input-affix${errors.amount_requested ? ' invalid' : ''}`}><span>₹</span>
                    <input type="number" inputMode="numeric" value={form.amount_requested} onChange={update('amount_requested')} />
                  </div>
                </Field>
                <Field label="Tenure" error={errors.tenure_months}
                  hint={form.tenure_months ? formatTenure(form.tenure_months) : '6 to 360 months'}>
                  <div className={`input-affix suffix${errors.tenure_months ? ' invalid' : ''}`}>
                    <input type="number" inputMode="numeric" value={form.tenure_months} onChange={update('tenure_months')} />
                    <span>months</span>
                  </div>
                </Field>
              </div>
            </div>
          </section>

          <section className="form-section">
            <div className="section-head"><h2>Purpose</h2><p>A short note for the reviewing officer.</p></div>
            <div className="section-body">
              <Field label="Purpose" error={errors.purpose} hint={`${form.purpose.length}/500`}>
                <textarea value={form.purpose} onChange={update('purpose')} maxLength={500} rows={3}
                  placeholder="e.g. Renovation of a family home" className={errors.purpose ? 'invalid' : ''} />
              </Field>
            </div>
          </section>

          {serverError && <div className="form-footer-alert"><Alert>{serverError}</Alert></div>}
          <div className="form-footer">
            <Link to="/applications" className="button ghost">Cancel</Link>
            <button className="primary" disabled={busy}>{busy ? 'Submitting…' : 'Submit application'}</button>
          </div>
        </div>

        <aside className="card summary-card">
          <div className="summary-label">Summary</div>
          <div className={`summary-amount${amount ? '' : ' subtle'}`}>{amount ? formatINR(amount) : '₹0'}</div>
          <div className="summary-sub">{label(form.loan_type)} loan{form.tenure_months ? ` · ${formatTenure(form.tenure_months)}` : ''}</div>
          <dl className="summary-list">
            <dt>Applicant</dt><dd>{applicant ? applicant.name : '—'}</dd>
            <dt>Initial status</dt><dd><StatusBadge status="submitted" /></dd>
          </dl>
          <div className="summary-label">Documents to collect</div>
          <ul className="doc-checklist compact">
            {REQUIRED_DOCS[form.loan_type].map((d) => <li key={d}><span className="check-dot" aria-hidden />{label(d)}</li>)}
          </ul>
        </aside>
      </form>
    </>
  );
}
