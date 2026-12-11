import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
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
    errors.amount_requested = 'Amount must be between ₹10,000 and ₹1,00,00,000.';
  }
  if (!form.tenure_months || !Number.isInteger(tenure) || tenure < 6 || tenure > 360) {
    errors.tenure_months = 'Tenure must be a whole number between 6 and 360 months.';
  }
  if (!form.purpose.trim()) errors.purpose = 'Purpose is required.';
  return errors;
}

function NewApplicantForm({ onCreated }) {
  const [form, setForm] = useState(EMPTY_APPLICANT);
  const [error, setError] = useState('');
  const update = (field) => (e) => setForm({ ...form, [field]: e.target.value });

  const submit = async (e) => {
    e.preventDefault();
    setError('');
    try {
      const created = await applicantsApi.create({
        ...form,
        credit_score: form.credit_score ? Number(form.credit_score) : null,
        annual_income: Number(form.annual_income),
      });
      setForm(EMPTY_APPLICANT);
      onCreated(created);
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  return (
    <form onSubmit={submit} className="form grid-2 subform">
      <label>Name<input value={form.name} onChange={update('name')} required /></label>
      <label>Email<input type="email" value={form.email} onChange={update('email')} required /></label>
      <label>Phone<input value={form.phone} onChange={update('phone')} minLength={7} maxLength={15} required /></label>
      <label>Credit score (optional)
        <input type="number" min={300} max={900} value={form.credit_score} onChange={update('credit_score')} />
      </label>
      <label>Annual income (₹)
        <input type="number" min={1} value={form.annual_income} onChange={update('annual_income')} required />
      </label>
      <label>Employment
        <select value={form.employment_status} onChange={update('employment_status')}>
          {EMPLOYMENT_STATUSES.map((s) => <option key={s} value={s}>{label(s)}</option>)}
        </select>
      </label>
      {error && <div className="alert error span-2">{error}</div>}
      <button className="span-2">Create applicant</button>
    </form>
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
    <div className="card">
      <h2>New loan application</h2>
      <form onSubmit={submit} className="form grid-2" noValidate>
        <label className="span-2">Applicant
          <div className="inline">
            <select value={form.applicant_id} onChange={update('applicant_id')}>
              <option value="">Select an applicant…</option>
              {applicants.map((a) => (
                <option key={a.id} value={a.id}>#{a.id} — {a.name} ({a.email})</option>
              ))}
            </select>
            <button type="button" onClick={() => setShowApplicantForm(!showApplicantForm)}>
              {showApplicantForm ? 'Cancel' : '+ New applicant'}
            </button>
          </div>
          {errors.applicant_id && <span className="field-error">{errors.applicant_id}</span>}
        </label>
        <label>Loan type
          <select value={form.loan_type} onChange={update('loan_type')}>
            {LOAN_TYPES.map((t) => <option key={t} value={t}>{label(t)}</option>)}
          </select>
        </label>
        <label>Amount requested (₹)
          <input type="number" value={form.amount_requested} onChange={update('amount_requested')} />
          {errors.amount_requested && <span className="field-error">{errors.amount_requested}</span>}
        </label>
        <label>Tenure (months)
          <input type="number" value={form.tenure_months} onChange={update('tenure_months')} />
          {errors.tenure_months && <span className="field-error">{errors.tenure_months}</span>}
        </label>
        <label className="span-2">Purpose
          <textarea value={form.purpose} onChange={update('purpose')} maxLength={500} rows={3} />
          {errors.purpose && <span className="field-error">{errors.purpose}</span>}
        </label>
        {serverError && <div className="alert error span-2">{serverError}</div>}
        <button className="primary span-2" disabled={busy}>{busy ? 'Submitting…' : 'Submit application'}</button>
      </form>
      {showApplicantForm && (
        <>
          <h3>New applicant</h3>
          <NewApplicantForm onCreated={onApplicantCreated} />
        </>
      )}
    </div>
  );
}
