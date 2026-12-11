import { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { applicationsApi, authStorage, errorMessage } from '../services/api';
import { DOC_TYPES, NEXT_STATUSES, formatDate, formatINR, label } from '../constants';
import StatusBadge from './StatusBadge';

const DOC_ABBR = {
  id_proof: 'ID', income_proof: 'INC', bank_statement: 'BNK', property_docs: 'PRP', employment_letter: 'EMP',
};

function StatusUpdateForm({ application, onUpdated }) {
  const role = authStorage.getUser()?.role;
  const options = NEXT_STATUSES[application.status] || [];
  const [newStatus, setNewStatus] = useState(options[0] || '');
  const [remarks, setRemarks] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => setNewStatus(options[0] || ''), [application.status]); // eslint-disable-line react-hooks/exhaustive-deps

  if (role === 'applicant') return <p className="muted small">Only loan officers and managers can update status.</p>;
  if (!options.length) return <p className="muted small">This application is in a final state.</p>;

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
      {options.length > 1 ? (
        <div className="segmented">
          {options.map((s) => (
            <button key={s} type="button" className={newStatus === s ? 'active' : ''} onClick={() => setNewStatus(s)}>
              {label(s)}
            </button>
          ))}
        </div>
      ) : null}
      <textarea
        rows={2}
        value={remarks}
        onChange={(e) => setRemarks(e.target.value)}
        maxLength={1000}
        placeholder={newStatus === 'rejected' ? 'Reason for rejection (required)' : 'Remarks (optional)'}
      />
      {newStatus === 'disbursed' && role !== 'manager' && (
        <div className="alert warning">Only a manager can disburse an approved application.</div>
      )}
      {error && <div className="alert error">{error}</div>}
      <button className="primary block" disabled={busy}>
        {busy ? 'Updating…' : `Move to ${label(newStatus)}`}
      </button>
    </form>
  );
}

function DocumentUploadForm({ applicationId, onUploaded }) {
  const [docType, setDocType] = useState(DOC_TYPES[0]);
  const [fileName, setFileName] = useState('');
  const [error, setError] = useState('');

  const submit = async (e) => {
    e.preventDefault();
    setError('');
    try {
      await applicationsApi.addDocument(applicationId, { doc_type: docType, file_name: fileName.trim() });
      setFileName('');
      onUploaded();
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  return (
    <>
      <form onSubmit={submit} className="doc-form">
        <select value={docType} onChange={(e) => setDocType(e.target.value)} aria-label="Document type">
          {DOC_TYPES.map((t) => <option key={t} value={t}>{label(t)}</option>)}
        </select>
        <input placeholder="File name, e.g. aadhaar.pdf" value={fileName} onChange={(e) => setFileName(e.target.value)} required />
        <button>Add</button>
      </form>
      {error && <div className="alert error" style={{ margin: '0 24px 16px' }}>{error}</div>}
    </>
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

  const verify = async (docId) => {
    try {
      await applicationsApi.verifyDocument(id, docId);
      load();
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  if (loading) return <div className="spinner" aria-label="Loading" />;
  if (!application) {
    return (
      <>
        <Link to="/applications" className="back-link">← Applications</Link>
        <div className="alert error">{error || 'Application not found.'}</div>
      </>
    );
  }

  const { applicant } = application;
  const history = [...application.status_history].reverse();

  return (
    <>
      <Link to="/applications" className="back-link">← Applications</Link>
      <div className="page-header">
        <div>
          <div className="title-row">
            <h2>Application #{application.id}</h2>
            <StatusBadge status={application.status} />
          </div>
          <p className="muted">{applicant?.name} · {application.purpose}</p>
        </div>
      </div>
      {error && <div className="alert error" style={{ marginBottom: 16 }}>{error}</div>}

      <div className="card stat-strip">
        <div><div className="stat-label">Amount</div><div className="stat-value">{formatINR(application.amount_requested)}</div></div>
        <div><div className="stat-label">Loan type</div><div className="stat-value">{label(application.loan_type)}</div></div>
        <div><div className="stat-label">Tenure</div><div className="stat-value">{application.tenure_months} months</div></div>
        <div><div className="stat-label">Submitted</div><div className="stat-value">{formatDate(application.submitted_at)}</div></div>
      </div>

      <div className="layout-detail">
        <div className="stack">
          <section className="card">
            <div className="card-header"><h3>Applicant</h3></div>
            <div className="card-body">
              {applicant ? (
                <dl className="details">
                  <dt>Name</dt><dd>{applicant.name}</dd>
                  <dt>Email</dt><dd>{applicant.email}</dd>
                  <dt>Phone</dt><dd>{applicant.phone}</dd>
                  <dt>Employment</dt><dd>{label(applicant.employment_status)}</dd>
                  <dt>Annual income</dt><dd>{formatINR(applicant.annual_income)}</dd>
                  <dt>Credit score</dt><dd>{applicant.credit_score ?? '—'}</dd>
                </dl>
              ) : <p className="muted">Applicant details unavailable.</p>}
            </div>
          </section>

          <section className="card">
            <div className="card-header">
              <h3>Documents</h3>
              <span className="subtle small">{application.documents.length} uploaded</span>
            </div>
            {application.documents.length === 0 ? (
              <div className="card-body"><p className="muted">No documents yet.</p></div>
            ) : (
              <ul className="doc-list">
                {application.documents.map((doc) => (
                  <li key={doc.id}>
                    <span className="doc-icon">{DOC_ABBR[doc.doc_type] || 'DOC'}</span>
                    <div className="doc-main">
                      <div className="name">{doc.file_name}</div>
                      <div className="subtle small">{label(doc.doc_type)} · {formatDate(doc.uploaded_at)}</div>
                    </div>
                    {doc.verified ? (
                      <span className="verified">✓ Verified</span>
                    ) : role !== 'applicant' ? (
                      <button className="btn-sm" onClick={() => verify(doc.id)}>Verify</button>
                    ) : (
                      <span className="subtle small">Pending</span>
                    )}
                  </li>
                ))}
              </ul>
            )}
            <DocumentUploadForm applicationId={application.id} onUploaded={load} />
          </section>
        </div>

        <div className="stack">
          <section className="card">
            <div className="card-header"><h3>Update status</h3></div>
            <div className="card-body">
              <StatusUpdateForm application={application} onUpdated={setApplication} />
            </div>
          </section>

          <section className="card">
            <div className="card-header"><h3>Activity</h3></div>
            <div className="card-body">
              <ol className="timeline">
                {history.map((entry) => (
                  <li key={entry.id} className={`t-${entry.new_status}`}>
                    <div className="t-title">
                      {entry.old_status ? `Moved to ${label(entry.new_status)}` : 'Application submitted'}
                    </div>
                    <div className="subtle small">{formatDate(entry.changed_at)} · {entry.changed_by}</div>
                    {entry.remarks && entry.old_status && <div className="t-remark">{entry.remarks}</div>}
                  </li>
                ))}
              </ol>
            </div>
          </section>
        </div>
      </div>
    </>
  );
}
