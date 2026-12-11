import { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, Check, CircleDashed, FileText, Lock, Plus, ShieldCheck } from 'lucide-react';
import { applicationsApi, authStorage, errorMessage } from '../services/api';
import {
  DOC_TYPES, NEXT_STATUSES, REQUIRED_DOCS, amountInWords, formatDate, formatDay, formatINR, formatTenure, label,
} from '../constants';
import StatusBadge, { STATUS_ICONS } from './StatusBadge';
import { Alert, EmptyState, Skeleton } from './ui';

const STEP_INDEX = { submitted: 0, under_review: 1, approved: 2, rejected: 2, disbursed: 3 };

function ProgressSteps({ application }) {
  const { status, status_history: history } = application;
  const reached = STEP_INDEX[status];
  const when = (s) => history.find((h) => h.new_status === s)?.changed_at;
  const decision = status === 'rejected' ? 'rejected' : 'approved';
  const steps = [
    { key: 'submitted', text: 'Submitted' },
    { key: 'under_review', text: 'Under review' },
    { key: decision, text: reached >= 2 ? label(decision) : 'Decision' },
    { key: 'disbursed', text: 'Disbursed', skipped: status === 'rejected' },
  ];

  return (
    <ol className="steps" aria-label="Application progress">
      {steps.map((step, i) => {
        const state = step.skipped ? 'skipped' : i < reached ? 'done' : i === reached ? 'current' : 'upcoming';
        const tone = state === 'upcoming' || state === 'skipped' ? '' : ` step-${step.key}`;
        return (
          <li key={step.text} className={`step step-${state}${tone}`} aria-current={state === 'current' ? 'step' : undefined}>
            <span className="step-marker" aria-hidden>
              {state === 'done' ? <Check size={12} strokeWidth={3} /> : null}
            </span>
            <span className="step-text">{step.text}</span>
            <span className="step-meta">
              {step.skipped ? 'Not applicable' : state === 'upcoming' ? 'Pending' : formatDay(when(step.key))}
            </span>
          </li>
        );
      })}
    </ol>
  );
}

function StatusAction({ application, onUpdated }) {
  const role = authStorage.getUser()?.role;
  const options = NEXT_STATUSES[application.status] || [];
  const [newStatus, setNewStatus] = useState(options[0] || '');
  const [remarks, setRemarks] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => setNewStatus(options[0] || ''), [application.status]); // eslint-disable-line react-hooks/exhaustive-deps

  if (role === 'applicant') {
    return <p className="note"><Lock size={14} aria-hidden />Only loan officers and managers can update status.</p>;
  }
  if (!options.length) {
    return <p className="note"><Lock size={14} aria-hidden />This application is in a final state. No further transitions.</p>;
  }

  const submit = async (e) => {
    e.preventDefault();
    if (newStatus === 'rejected' && !remarks.trim()) {
      setError('Add a reason when rejecting an application.');
      return;
    }
    setError('');
    setBusy(true);
    try {
      onUpdated(await applicationsApi.updateStatus(application.id, { new_status: newStatus, remarks: remarks || null }));
      setRemarks('');
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <form onSubmit={submit} className="form">
      <div className="option-list" role="radiogroup" aria-label="Next status">
        {options.map((s) => {
          const Icon = STATUS_ICONS[s];
          return (
            <button key={s} type="button" role="radio" aria-checked={newStatus === s}
              className={`option option-${s}${newStatus === s ? ' active' : ''}`} onClick={() => setNewStatus(s)}>
              <Icon size={16} strokeWidth={2} aria-hidden />{label(s)}
            </button>
          );
        })}
      </div>
      <textarea
        rows={3}
        value={remarks}
        onChange={(e) => setRemarks(e.target.value)}
        maxLength={1000}
        aria-label="Remarks"
        placeholder={newStatus === 'rejected' ? 'Reason for rejection (required)' : 'Remarks for the audit trail (optional)'}
      />
      {newStatus === 'disbursed' && role !== 'manager' && (
        <Alert tone="warning">Only a branch manager can disburse an approved application.</Alert>
      )}
      {error && <Alert>{error}</Alert>}
      <button className={`block ${newStatus === 'rejected' ? 'danger' : 'primary'}`} disabled={busy}>
        {busy ? 'Updating…' : `Move to ${label(newStatus).toLowerCase()}`}
      </button>
    </form>
  );
}

function Documents({ application, role, onChange, onError }) {
  const required = REQUIRED_DOCS[application.loan_type] || [];
  const docs = application.documents;
  const missing = required.filter((t) => !docs.some((d) => d.doc_type === t));
  const [docType, setDocType] = useState(missing[0] || DOC_TYPES[0]);
  const [fileName, setFileName] = useState('');
  const [error, setError] = useState('');

  const rows = [
    ...required.flatMap((t) => {
      const ofType = docs.filter((d) => d.doc_type === t);
      return ofType.length ? ofType : [{ missing: true, doc_type: t }];
    }),
    ...docs.filter((d) => !required.includes(d.doc_type)),
  ];

  const verify = async (docId) => {
    try {
      await applicationsApi.verifyDocument(application.id, docId);
      onChange();
    } catch (err) {
      onError(errorMessage(err));
    }
  };

  const add = async (e) => {
    e.preventDefault();
    setError('');
    try {
      await applicationsApi.addDocument(application.id, { doc_type: docType, file_name: fileName.trim() });
      setFileName('');
      onChange();
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  const received = required.length - missing.length;

  return (
    <section className="card">
      <div className="card-header">
        <div>
          <h2>Documents</h2>
          <p className="muted small">{label(application.loan_type)} loan checklist</p>
        </div>
        <div className="meter-wrap" title={`${received} of ${required.length} required documents received`}>
          <span className="small muted num">{received}/{required.length} received</span>
          <div className="meter"><div className="meter-fill" style={{ width: `${(received / required.length) * 100}%` }} /></div>
        </div>
      </div>
      <ul className="doc-list">
        {rows.map((doc) => (
          <li key={doc.missing ? `missing-${doc.doc_type}` : doc.id} className={doc.missing ? 'is-missing' : ''}>
            <span className="doc-icon" aria-hidden>
              {doc.missing ? <CircleDashed size={16} strokeWidth={1.75} /> : <FileText size={16} strokeWidth={1.75} />}
            </span>
            <div className="doc-main">
              <div className="doc-name">{doc.missing ? label(doc.doc_type) : doc.file_name}</div>
              <div className="doc-sub">
                {doc.missing ? 'Required, not yet received' : `${label(doc.doc_type)} · ${formatDate(doc.uploaded_at)}`}
              </div>
            </div>
            {doc.missing ? (
              <span className="tag">Missing</span>
            ) : doc.verified ? (
              <span className="tag tag-verified"><ShieldCheck size={13} strokeWidth={2} aria-hidden />Verified</span>
            ) : role !== 'applicant' ? (
              <button className="sm" onClick={() => verify(doc.id)}>Verify</button>
            ) : (
              <span className="tag">Pending review</span>
            )}
          </li>
        ))}
      </ul>
      <form onSubmit={add} className="doc-form">
        <select value={docType} onChange={(e) => setDocType(e.target.value)} aria-label="Document type">
          {DOC_TYPES.map((t) => <option key={t} value={t}>{label(t)}</option>)}
        </select>
        <input placeholder="File name, e.g. aadhaar.pdf" value={fileName} onChange={(e) => setFileName(e.target.value)} required aria-label="File name" />
        <button><Plus size={15} aria-hidden />Add</button>
      </form>
      {error && <div className="card-footer-alert"><Alert>{error}</Alert></div>}
    </section>
  );
}

function DetailSkeleton() {
  return (
    <div aria-busy="true" aria-label="Loading application">
      <Skeleton width={110} height={14} style={{ marginBottom: 28 }} />
      <Skeleton width={260} height={28} style={{ marginBottom: 12 }} />
      <Skeleton width={340} height={14} style={{ marginBottom: 36 }} />
      <div className="card" style={{ height: 96, marginBottom: 24 }} />
      <div className="layout-detail">
        <div className="card" style={{ height: 320 }} />
        <div className="card" style={{ height: 320 }} />
      </div>
    </div>
  );
}

export default function ApplicationDetail() {
  const { id } = useParams();
  const role = authStorage.getUser()?.role;
  const [application, setApplication] = useState(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  const load = useCallback(() => {
    setError('');
    return applicationsApi
      .get(id)
      .then(setApplication)
      .catch((err) => setError(errorMessage(err)))
      .finally(() => setLoading(false));
  }, [id]);

  useEffect(() => {
    setLoading(true);
    load();
  }, [load]);

  const back = <Link to="/applications" className="back-link"><ArrowLeft size={15} aria-hidden />Applications</Link>;

  if (loading) return <DetailSkeleton />;
  if (!application) {
    return (
      <>
        {back}
        <div className="card">
          <EmptyState icon={FileText} title="Application not found" action={<Link to="/applications" className="button">Back to applications</Link>}>
            {error || 'It may have been removed, or the link is incorrect.'}
          </EmptyState>
        </div>
      </>
    );
  }

  const { applicant } = application;
  const history = [...application.status_history].reverse();

  return (
    <>
      {back}
      <header className="detail-header">
        <div>
          <div className="eyebrow">Application #{application.id}</div>
          <div className="title-row">
            <h1>{applicant?.name || `Applicant #${application.applicant_id}`}</h1>
            <StatusBadge status={application.status} />
          </div>
          <p className="page-description">{label(application.loan_type)} loan · submitted {formatDay(application.submitted_at)}</p>
        </div>
        <div className="detail-amount">
          <div className="summary-label">Amount requested</div>
          <div className="hero-amount">{formatINR(application.amount_requested)}</div>
          <div className="muted small">{amountInWords(application.amount_requested)} over {formatTenure(application.tenure_months)}</div>
        </div>
      </header>

      <div className="card steps-card"><ProgressSteps application={application} /></div>

      {error && <Alert>{error}</Alert>}

      <div className="layout-detail">
        <div className="stack">
          <section className="card">
            <div className="card-header"><h2>Loan</h2></div>
            <dl className="details">
              <dt>Loan type</dt><dd>{label(application.loan_type)}</dd>
              <dt>Amount</dt><dd className="num-left">{formatINR(application.amount_requested)}</dd>
              <dt>Tenure</dt><dd>{application.tenure_months} months ({formatTenure(application.tenure_months)})</dd>
              <dt>Purpose</dt><dd>{application.purpose}</dd>
              <dt>Last updated</dt><dd>{formatDate(application.updated_at)}</dd>
            </dl>
          </section>

          <section className="card">
            <div className="card-header"><h2>Applicant</h2></div>
            {applicant ? (
              <dl className="details">
                <dt>Name</dt><dd>{applicant.name}</dd>
                <dt>Email</dt><dd>{applicant.email}</dd>
                <dt>Phone</dt><dd>{applicant.phone}</dd>
                <dt>Employment</dt><dd>{label(applicant.employment_status)}</dd>
                <dt>Annual income</dt><dd className="num-left">{formatINR(applicant.annual_income)}</dd>
                <dt>Credit score</dt><dd className="num-left">{applicant.credit_score ?? 'Not available'}</dd>
              </dl>
            ) : <p className="card-body muted">Applicant details unavailable.</p>}
          </section>

          <Documents application={application} role={role} onChange={load} onError={setError} />
        </div>

        <div className="stack">
          <section className="card">
            <div className="card-header"><h2>Next step</h2></div>
            <div className="card-body"><StatusAction application={application} onUpdated={setApplication} /></div>
          </section>

          <section className="card">
            <div className="card-header"><h2>Activity</h2></div>
            <div className="card-body">
              <ol className="timeline">
                {history.map((entry) => {
                  const Icon = STATUS_ICONS[entry.new_status];
                  return (
                    <li key={entry.id} className={`t-${entry.new_status}`}>
                      <span className="t-marker" aria-hidden><Icon size={12} strokeWidth={2.25} /></span>
                      <div className="t-title">
                        {entry.old_status ? `Moved to ${label(entry.new_status).toLowerCase()}` : 'Application submitted'}
                      </div>
                      <div className="t-meta">{formatDate(entry.changed_at)} · {entry.changed_by}</div>
                      {entry.remarks && entry.old_status && <div className="t-remark">{entry.remarks}</div>}
                    </li>
                  );
                })}
              </ol>
            </div>
          </section>
        </div>
      </div>
    </>
  );
}
