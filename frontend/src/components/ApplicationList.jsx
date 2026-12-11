import { useEffect, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { ChevronLeft, ChevronRight, FilePlus2, Inbox, SearchX, X } from 'lucide-react';
import { applicationsApi, dashboardApi, errorMessage } from '../services/api';
import { LOAN_TYPES, STATUSES, formatDay, formatINR, formatTenure, label } from '../constants';
import StatusBadge from './StatusBadge';
import { Alert, EmptyState, PageHeader, SkeletonRows } from './ui';

const PAGE_SIZE = 20;
const COLUMNS = 6;

export default function ApplicationList() {
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const status = params.get('status') || '';
  const loanType = params.get('loan_type') || '';
  const dateFrom = params.get('date_from') || '';
  const dateTo = params.get('date_to') || '';
  const page = Number(params.get('page')) || 1;

  const [data, setData] = useState(null);
  const [counts, setCounts] = useState(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    dashboardApi.summary().then(setCounts).catch(() => setCounts(null));
  }, []);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError('');
    const query = { page, limit: PAGE_SIZE };
    if (status) query.status = status;
    if (loanType) query.loan_type = loanType;
    if (dateFrom) query.date_from = dateFrom;
    if (dateTo) query.date_to = dateTo;
    applicationsApi
      .list(query)
      .then((result) => !cancelled && setData(result))
      .catch((err) => !cancelled && setError(errorMessage(err)))
      .finally(() => !cancelled && setLoading(false));
    return () => { cancelled = true; };
  }, [status, loanType, dateFrom, dateTo, page]);

  const setFilter = (key, value) => {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    next.delete('page');
    setParams(next);
  };

  const goToPage = (p) => {
    const next = new URLSearchParams(params);
    next.set('page', String(p));
    setParams(next);
  };

  const filtered = Boolean(status || loanType || dateFrom || dateTo);
  const secondaryFiltered = Boolean(loanType || dateFrom || dateTo);
  const totalPages = data ? Math.max(1, Math.ceil(data.total_count / PAGE_SIZE)) : 1;
  const first = data ? (page - 1) * PAGE_SIZE + 1 : 0;
  const last = data ? Math.min(page * PAGE_SIZE, data.total_count) : 0;

  const tabs = [{ value: '', text: 'All', count: counts?.total_applications },
    ...STATUSES.map((s) => ({ value: s, text: label(s), count: counts?.by_status?.[s] ?? 0 }))];

  return (
    <>
      <PageHeader
        title="Applications"
        description="Review, filter and open any loan application."
        actions={(
          <Link to="/applications/new" className="button primary">
            <FilePlus2 size={16} strokeWidth={1.75} aria-hidden />New application
          </Link>
        )}
      />

      <div className="tabs" role="tablist" aria-label="Filter by status">
        {tabs.map((t) => (
          <button
            key={t.value || 'all'}
            role="tab"
            aria-selected={status === t.value}
            className={`tab${status === t.value ? ' active' : ''}`}
            onClick={() => setFilter('status', t.value)}
          >
            {t.value && <span className={`dot dot-${t.value}`} aria-hidden />}
            {t.text}
            {counts && <span className="tab-count">{t.count}</span>}
          </button>
        ))}
      </div>

      <div className="filter-bar">
        <select value={loanType} onChange={(e) => setFilter('loan_type', e.target.value)} aria-label="Loan type">
          <option value="">All loan types</option>
          {LOAN_TYPES.map((t) => <option key={t} value={t}>{label(t)} loan</option>)}
        </select>
        <div className="date-range">
          <input type="date" value={dateFrom} max={dateTo || undefined} onChange={(e) => setFilter('date_from', e.target.value)} aria-label="Submitted from" />
          <span className="subtle">to</span>
          <input type="date" value={dateTo} min={dateFrom || undefined} onChange={(e) => setFilter('date_to', e.target.value)} aria-label="Submitted to" />
        </div>
        {secondaryFiltered && (
          <button className="ghost sm" onClick={() => setParams(status ? { status } : {})}>
            <X size={14} aria-hidden />Clear filters
          </button>
        )}
      </div>

      {error && <Alert>{error}</Alert>}

      <div className={`card table-card${loading && data ? ' is-refreshing' : ''}`}>
        {data && data.items.length === 0 && !loading ? (
          filtered ? (
            <EmptyState icon={SearchX} title="No applications match these filters"
              action={<button onClick={() => setParams({})}>Reset filters</button>}>
              Try another status, loan type or date range.
            </EmptyState>
          ) : (
            <EmptyState icon={Inbox} title="No applications yet"
              action={<Link to="/applications/new" className="button primary">Create the first application</Link>}>
              New applications start in Submitted and appear here.
            </EmptyState>
          )
        ) : (
          <div className="table-scroll">
            <table className="table">
              <thead>
                <tr>
                  <th>Applicant</th>
                  <th className="hide-sm">Loan</th>
                  <th className="num">Amount</th>
                  <th className="num hide-sm">Tenure</th>
                  <th>Status</th>
                  <th className="hide-sm">Submitted</th>
                </tr>
              </thead>
              {!data ? <SkeletonRows columns={COLUMNS} /> : (
                <tbody>
                  {data.items.map((app) => (
                    <tr key={app.id} className="clickable" onClick={() => navigate(`/applications/${app.id}`)}>
                      <td>
                        <Link to={`/applications/${app.id}`} className="row-title" onClick={(e) => e.stopPropagation()}>
                          {app.applicant_name || `Applicant #${app.applicant_id}`}
                        </Link>
                        <div className="row-sub">#{app.id} · {app.purpose}</div>
                      </td>
                      <td className="muted hide-sm">{label(app.loan_type)}</td>
                      <td className="num strong">{formatINR(app.amount_requested)}</td>
                      <td className="num muted hide-sm">{formatTenure(app.tenure_months)}</td>
                      <td><StatusBadge status={app.status} /></td>
                      <td className="muted nowrap hide-sm">{formatDay(app.submitted_at)}</td>
                    </tr>
                  ))}
                </tbody>
              )}
            </table>
          </div>
        )}

        {data && data.total_count > 0 && (
          <div className="pagination">
            <span>{first}–{last} of {data.total_count}</span>
            <div className="pager">
              <button className="icon-button bordered" disabled={page <= 1} onClick={() => goToPage(page - 1)} aria-label="Previous page">
                <ChevronLeft size={16} />
              </button>
              <span className="page-indicator">Page {page} of {totalPages}</span>
              <button className="icon-button bordered" disabled={page >= totalPages} onClick={() => goToPage(page + 1)} aria-label="Next page">
                <ChevronRight size={16} />
              </button>
            </div>
          </div>
        )}
      </div>
    </>
  );
}
