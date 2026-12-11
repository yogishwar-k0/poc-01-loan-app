import { useEffect, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { applicationsApi, errorMessage } from '../services/api';
import { LOAN_TYPES, STATUSES, formatDate, formatINR, label } from '../constants';
import StatusBadge from './StatusBadge';

const PAGE_SIZE = 20;

export default function ApplicationList() {
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const status = params.get('status') || '';
  const loanType = params.get('loan_type') || '';
  const page = Number(params.get('page')) || 1;

  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError('');
    const query = { page, limit: PAGE_SIZE };
    if (status) query.status = status;
    if (loanType) query.loan_type = loanType;
    applicationsApi
      .list(query)
      .then((result) => !cancelled && setData(result))
      .catch((err) => !cancelled && setError(errorMessage(err)))
      .finally(() => !cancelled && setLoading(false));
    return () => { cancelled = true; };
  }, [status, loanType, page]);

  const setFilter = (key) => (e) => {
    const next = new URLSearchParams(params);
    if (e.target.value) next.set(key, e.target.value);
    else next.delete(key);
    next.delete('page');
    setParams(next);
  };

  const goToPage = (p) => {
    const next = new URLSearchParams(params);
    next.set('page', String(p));
    setParams(next);
  };

  const filtered = Boolean(status || loanType);
  const totalPages = data ? Math.max(1, Math.ceil(data.total_count / PAGE_SIZE)) : 1;

  return (
    <>
      <div className="page-header">
        <div>
          <h2>Applications</h2>
          <p className="muted">Review and track every loan application.</p>
        </div>
        <Link to="/applications/new" className="button primary">New application</Link>
      </div>

      {error && <div className="alert error" style={{ marginBottom: 16 }}>{error}</div>}

      <div className="card">
        <div className="toolbar">
          <select value={status} onChange={setFilter('status')} aria-label="Filter by status">
            <option value="">All statuses</option>
            {STATUSES.map((s) => <option key={s} value={s}>{label(s)}</option>)}
          </select>
          <select value={loanType} onChange={setFilter('loan_type')} aria-label="Filter by loan type">
            <option value="">All loan types</option>
            {LOAN_TYPES.map((t) => <option key={t} value={t}>{label(t)}</option>)}
          </select>
          {filtered && <button className="ghost btn-sm" onClick={() => setParams({})}>Clear</button>}
          {data && <span className="count">{data.total_count} result{data.total_count === 1 ? '' : 's'}</span>}
        </div>

        {loading ? (
          <div className="spinner" aria-label="Loading" />
        ) : data && data.items.length === 0 ? (
          <div className="empty">
            <h3>{filtered ? 'No matching applications' : 'No applications yet'}</h3>
            <p className="muted">{filtered ? 'Try a different filter.' : 'Submitted applications will appear here.'}</p>
            {!filtered && <Link to="/applications/new" className="button">Create the first one</Link>}
          </div>
        ) : data && (
          <>
            <table className="table">
              <thead>
                <tr>
                  <th>ID</th><th>Applicant</th><th>Type</th><th className="num">Amount</th>
                  <th>Status</th><th>Submitted</th>
                </tr>
              </thead>
              <tbody>
                {data.items.map((app) => (
                  <tr key={app.id} className="clickable" onClick={() => navigate(`/applications/${app.id}`)}>
                    <td className="id">#{app.id}</td>
                    <td className="primary-cell">{app.applicant_name || `Applicant #${app.applicant_id}`}</td>
                    <td className="muted">{label(app.loan_type)}</td>
                    <td className="num">{formatINR(app.amount_requested)}</td>
                    <td><StatusBadge status={app.status} /></td>
                    <td className="muted">{formatDate(app.submitted_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {totalPages > 1 && (
              <div className="pagination">
                <span>Page {page} of {totalPages}</span>
                <div className="pager">
                  <button className="btn-sm" disabled={page <= 1} onClick={() => goToPage(page - 1)}>Previous</button>
                  <button className="btn-sm" disabled={page >= totalPages} onClick={() => goToPage(page + 1)}>Next</button>
                </div>
              </div>
            )}
          </>
        )}
      </div>
    </>
  );
}
