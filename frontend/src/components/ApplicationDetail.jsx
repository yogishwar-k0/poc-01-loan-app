import { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { applicationsApi, authStorage, errorMessage } from '../services/api';
import { DOC_TYPES, NEXT_STATUSES, formatDate, formatINR, label } from '../constants';
import StatusBadge from './StatusBadge';

function StatusUpdateForm({ application, onUpdated }) {
  const role = authStorage.getUser()?.role;
  const options = NEXT_STATUSES[application.status] || [];
  const [newStatus, setNewStatus] = useState(options[0] || '');
  const [remarks, setRemarks] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => setNewStatus(options[0] || ''), [application.status]); // eslint-disable-line react-hooks/exhaustive-deps

  if (role === 'applicant') return <p className="muted">Only loan officers and managers can update status.</p>;
  if (!options.length) return <p className="muted">This application is in a final state.</p>;

  const submit = async (e) => {
    e.preventDefault();
    if (newStatus === 'rejected' && !remarks.trim()) {
      setError('A reason is required when rejecting an application.');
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
      <label>Move to
        <select value={newStatus} onChange={(e) => setNewStatus(e.target.value)}>
          {options.map((s) => <option key={s} value={s}>{label(s)}</option>)}
        </select>
      </label>
      <label>Remarks
        <input value={remarks} onChange={(e) => setRemarks(e.target.value)} maxLength={1000} />
      </label>
      {newStatus === 'disbursed' && role !== 'manager' && (
        <div className="alert warning">Only a manager can disburse an approved application.</div>
      )}
      {error && <div className="alert error">{error}</div>}
      <button className="primary" disabled={busy}>{busy ? 'Updating…' : 'Update status'}</button>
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
    <form onSubmit={submit} className="form inline-form">
      <select value={docType} onChange={(e) => setDocType(e.target.value)}>
        {DOC_TYPES.map((t) => <option key={t} value={t}>{label(t)}</option>)}
      </select>
      <input placeholder="File name, e.g. aadhaar.pdf" value={fileName} onChange={(e) => setFileName(e.target.value)} required />
      <button>Add document</button>
      {error && <div className="alert error">{error}</div>}
    </form>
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
  if (!application) return <div className="alert error">{error || 'Application not found.'}</div>;

  const { applicant } = application;

  return (
    <div>
      <p><Link to="/applications">← Back to applications</Link></p>
      <div className="page-header">
        <h2>Application #{application.id}</h2>
        <StatusBadge status={application.status} />
      </div>
      {error && <div className="alert error">{error}</div>}

      <div className="grid-2">
        <section className="card">
          <h3>Loan</h3>
          <dl className="details">
            <dt>Loan type</dt><dd>{label(application.loan_type)}</dd>
            <dt>Amount requested</dt><dd>{formatINR(application.amount_requested)}</dd>
            <dt>Tenure</dt><dd>{application.tenure_months} months</dd>
            <dt>Purpose</dt><dd>{application.purpose}</dd>
            <dt>Submitted</dt><dd>{formatDate(application.submitted_at)}</dd>
            <dt>Last updated</dt><dd>{formatDate(application.updated_at)}</dd>
          </dl>
        </section>
        <section className="card">
          <h3>Applicant</h3>
          {applicant ? (
            <dl className="details">
              <dt>Name</dt><dd>{applicant.name}</dd>
              <dt>Email</dt><dd>{applicant.email}</dd>
              <dt>Phone</dt><dd>{applicant.phone}</dd>
              <dt>Employment</dt><dd>{label(applicant.employment_status)}</dd>
              <dt>Annual income</dt><dd>{formatINR(applicant.annual_income)}</dd>
              <dt>Credit score</dt><dd>{applicant.credit_score ?? 'N/A'}</dd>
            </dl>
          ) : <p className="muted">Applicant details unavailable.</p>}
        </section>

        <section className="card">
          <h3>Status history</h3>
          <ol className="timeline">
            {application.status_history.map((entry) => (
              <li key={entry.id} className={`timeline-item timeline-${entry.new_status}`}>
                <div className="timeline-title">
                  {entry.old_status ? <>{label(entry.old_status)} → </> : null}
                  <strong>{label(entry.new_status)}</strong>
                </div>
                <div className="muted small">{formatDate(entry.changed_at)} · {entry.changed_by}</div>
                {entry.remarks && <div className="small">{entry.remarks}</div>}
              </li>
            ))}
          </ol>
          <h4>Update status</h4>
          <StatusUpdateForm application={application} onUpdated={setApplication} />
        </section>

        <section className="card">
          <h3>Documents</h3>
          {application.documents.length === 0 ? (
            <p className="muted">No documents uploaded yet.</p>
          ) : (
            <table className="table compact">
              <thead><tr><th>Type</th><th>File</th><th>Uploaded</th><th>Verified</th></tr></thead>
              <tbody>
                {application.documents.map((doc) => (
                  <tr key={doc.id}>
                    <td>{label(doc.doc_type)}</td>
                    <td>{doc.file_name}</td>
                    <td>{formatDate(doc.uploaded_at)}</td>
                    <td>
                      {doc.verified ? '✅ Yes' : role !== 'applicant'
                        ? <button className="small" onClick={() => verify(doc.id)}>Verify</button>
                        : 'Pending'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          <h4>Add document</h4>
          <DocumentUploadForm applicationId={application.id} onUploaded={load} />
        </section>
      </div>
    </div>
  );
}
