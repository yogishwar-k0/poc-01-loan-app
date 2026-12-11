import { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { applicationsApi, errorMessage } from '../services/api';
import { LOAN_TYPES, STATUSES, formatDate, formatINR, label } from '../constants';
import StatusBadge from './StatusBadge';

const PAGE_SIZE = 20;

export default function ApplicationList() {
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

  const totalPages = data ? Math.max(1, Math.ceil(data.total_count / PAGE_SIZE)) : 1;

  return (
    <div>
      <div className="page-header">
        <h2>Applications</h2>
        <Link to="/applications/new" className="button primary">+ New application</Link>
      </div>

      <div className="filters">
        <label>Status
          <select value={status} onChange={setFilter('status')}>
            <option value="">All statuses</option>
            {STATUSES.map((s) => <option key={s} value={s}>{label(s)}</option>)}
          </select>
        </label>
        <label>Loan type
          <select value={loanType} onChange={setFilter('loan_type')}>
            <option value="">All loan types</option>
            {LOAN_TYPES.map((t) => <option key={t} value={t}>{label(t)}</option>)}
          </select>
        </label>
      </div>

      {error && <div className="alert error">{error}</div>}
      {loading ? (
        <div className="spinner" aria-label="Loading" />
      ) : data && data.items.length === 0 ? (
        <p className="muted">No applications match these filters.</p>
      ) : data && (
        <>
          <table className="table">
            <thead>
              <tr>
                <th>ID</th><th>Applicant</th><th>Loan type</th><th className="num">Amount</th>
                <th>Status</th><th>Submitted</th>
              </tr>
            </thead>
            <tbody>
              {data.items.map((app) => (
                <tr key={app.id}>
                  <td><Link to={`/applications/${app.id}`}>#{app.id}</Link></td>
                  <td>{app.applicant_name || `Applicant #${app.applicant_id}`}</td>
                  <td>{label(app.loan_type)}</td>
                  <td className="num">{formatINR(app.amount_requested)}</td>
                  <td><StatusBadge status={app.status} /></td>
                  <td>{formatDate(app.submitted_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <div className="pagination">
            <button disabled={page <= 1} onClick={() => goToPage(page - 1)}>Previous</button>
            <span>Page {page} of {totalPages} · {data.total_count} total</span>
            <button disabled={page >= totalPages} onClick={() => goToPage(page + 1)}>Next</button>
          </div>
        </>
      )}
    </div>
  );
}
