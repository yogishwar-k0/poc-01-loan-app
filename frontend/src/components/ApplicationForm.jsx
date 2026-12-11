import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { applicantsApi, applicationsApi, errorMessage } from '../services/api';
import { EMPLOYMENT_STATUSES, LOAN_TYPES, label } from '../constants';

const EMPTY_APPLICATION = { applicant_id: '', loan_type: 'personal', amount_requested: '', tenure_months: '', purpose: '' };
const EMPTY_APPLICANT = {
  name: '', email: '', phone: '', credit_score: '', annual_income: '', employment_status: 'salaried',
};

function validate(form) {
  const errors = {};
  const amount = Number(form.amount_requested);
  const tenure = Number(form.tenure_months);
  if (!form.applicant_id) errors.applicant_id = 'Select an applicant.';
  if (!form.amount_requested || amount < 10000 || amount > 10000000) {
    errors.amount_requested = 'Enter an amount between ₹10,000 and ₹1,00,00,000.';
  }
  if (!form.tenure_months || !Number.isInteger(tenure) || tenure < 6 || tenure > 360) {
    errors.tenure_months = 'Enter a whole number of months between 6 and 360.';
  }
  if (!form.purpose.trim()) errors.purpose = 'Purpose is required.';
  return errors;
}

function NewApplicantForm({ onCreated, onCancel }) {
  const [form, setForm] = useState(EMPTY_APPLICANT);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const update = (field) => (e) => setForm({ ...form, [field]: e.target.value });

  const submit = async (e) => {
    e.preventDefault();
    setError('');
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

  return (
    <div className="card">
      <div className="card-header">
        <div>
          <h3>New applicant</h3>
          <p className="muted small">They'll be selected for this application once saved.</p>
        </div>
      </div>
      <form onSubmit={submit} className="card-body form">
        <div className="form-grid">
          <label className="field"><span>Full name</span><input value={form.name} onChange={update('name')} required /></label>
          <label className="field"><span>Email</span><input type="email" value={form.email} onChange={update('email')} required /></label>
          <label className="field"><span>Phone</span><input value={form.phone} onChange={update('phone')} minLength={7} maxLength={15} required /></label>
          <label className="field"><span>Employment</span>
            <select value={form.employment_status} onChange={update('employment_status')}>
              {EMPLOYMENT_STATUSES.map((s) => <option key={s} value={s}>{label(s)}</option>)}
            </select>
          </label>
          <label className="field"><span>Annual income (₹)</span>
            <input type="number" min={1} value={form.annual_income} onChange={update('annual_income')} required />
          </label>
          <label className="field"><span>Credit score <span className="subtle">(optional)</span></span>
            <input type="number" min={300} max={900} value={form.credit_score} onChange={update('credit_score')} placeholder="300 – 900" />
          </label>
        </div>
        {error && <div className="alert error">{error}</div>}
        <div className="form-actions">
          <button type="button" className="ghost" onClick={onCancel}>Cancel</button>
          <button className="primary" disabled={busy}>{busy ? 'Saving…' : 'Save applicant'}</button>
        </div>
      </form>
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

  return (
    <div style={{ maxWidth: 720 }}>
      <Link to="/applications" className="back-link">← Applications</Link>
      <div className="page-header">
        <div>
          <h2>New application</h2>
          <p className="muted">Capture the loan request. It starts in the Submitted state.</p>
        </div>
      </div>

      <div className="stack">
        <div className="card">
          <form onSubmit={submit} className="card-body form" noValidate>
            <div className="field"><span>Applicant</span>
              <div className="input-row">
                <select value={form.applicant_id} onChange={update('applicant_id')} className={errors.applicant_id ? 'invalid' : ''}>
                  <option value="">Select an applicant…</option>
                  {applicants.map((a) => (
                    <option key={a.id} value={a.id}>{a.name} · {a.email}</option>
                  ))}
                </select>
                {!showApplicantForm && (
                  <button type="button" onClick={() => setShowApplicantForm(true)}>New applicant</button>
                )}
              </div>
              {errors.applicant_id && <span className="field-error">{errors.applicant_id}</span>}
            </div>

            <div className="form-grid">
              <div className="field span-2"><span>Loan type</span>
                <div className="segmented">
                  {LOAN_TYPES.map((t) => (
                    <button
                      key={t}
                      type="button"
                      className={form.loan_type === t ? 'active' : ''}
                      onClick={() => setForm({ ...form, loan_type: t })}
                    >
                      {label(t)}
                    </button>
                  ))}
                </div>
              </div>
              <label className="field"><span>Amount (₹)</span>
                <input type="number" value={form.amount_requested} onChange={update('amount_requested')}
                  placeholder="10,000 – 1,00,00,000" className={errors.amount_requested ? 'invalid' : ''} />
                {errors.amount_requested && <span className="field-error">{errors.amount_requested}</span>}
              </label>
              <label className="field"><span>Tenure (months)</span>
                <input type="number" value={form.tenure_months} onChange={update('tenure_months')}
                  placeholder="6 – 360" className={errors.tenure_months ? 'invalid' : ''} />
                {errors.tenure_months && <span className="field-error">{errors.tenure_months}</span>}
              </label>
              <label className="field span-2"><span>Purpose</span>
                <textarea value={form.purpose} onChange={update('purpose')} maxLength={500} rows={3}
                  placeholder="What is the loan for?" className={errors.purpose ? 'invalid' : ''} />
                {errors.purpose && <span className="field-error">{errors.purpose}</span>}
              </label>
            </div>

            {serverError && <div className="alert error">{serverError}</div>}
            <div className="form-actions">
              <Link to="/applications" className="button ghost">Cancel</Link>
              <button className="primary" disabled={busy}>{busy ? 'Submitting…' : 'Submit application'}</button>
            </div>
          </form>
        </div>

        {showApplicantForm && (
          <NewApplicantForm onCreated={onApplicantCreated} onCancel={() => setShowApplicantForm(false)} />
        )}
      </div>
    </div>
  );
}
