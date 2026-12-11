import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ChevronRight, FilePlus2, Inbox, RefreshCw } from 'lucide-react';
import { dashboardApi, errorMessage } from '../services/api';
import { LOAN_TYPES, STATUSES, formatINR, formatINRCompact, label } from '../constants';
import { STATUS_ICONS } from './StatusBadge';
import { Alert, EmptyState, PageHeader, Skeleton } from './ui';

const pct = (part, whole) => (whole ? Math.round((part / whole) * 100) : 0);

function StatTile({ title, value, detail, fullValue }) {
  return (
    <div className="card stat">
      <div className="stat-label">{title}</div>
      <div className="stat-value" title={fullValue}>{value}</div>
      {detail && <div className="stat-detail">{detail}</div>}
    </div>
  );
}

function StatusDistribution({ byStatus, total }) {
  return (
    <section className="card">
      <div className="card-header">
        <div>
          <h2>Status distribution</h2>
          <p className="muted small">Share of all {total} applications</p>
        </div>
      </div>
      <div className="card-body">
        <div className="share-bar" role="img"
          aria-label={STATUSES.map((s) => `${label(s)} ${byStatus[s] || 0}`).join(', ')}>
          {STATUSES.filter((s) => byStatus[s]).map((s) => (
            <Link key={s} to={`/applications?status=${s}`} className={`share-seg fill-${s}`}
              style={{ flexGrow: byStatus[s] }} title={`${label(s)}: ${byStatus[s]} (${pct(byStatus[s], total)}%)`}
              aria-label={`${label(s)}: ${byStatus[s]}`} />
          ))}
        </div>
      </div>
      <table className="legend-table">
        <thead className="visually-hidden">
          <tr><th>Status</th><th>Applications</th><th>Share</th><th /></tr>
        </thead>
        <tbody>
          {STATUSES.map((s) => {
            const Icon = STATUS_ICONS[s];
            const count = byStatus[s] || 0;
            return (
              <tr key={s}>
                <td>
                  <Link to={`/applications?status=${s}`} className="legend-key">
                    <span className={`dot dot-${s}`} aria-hidden />
                    <Icon size={14} strokeWidth={1.75} className="subtle" aria-hidden />
                    {label(s)}
                  </Link>
                </td>
                <td className="num strong">{count}</td>
                <td className="num muted">{pct(count, total)}%</td>
                <td className="chev"><ChevronRight size={15} className="subtle" aria-hidden /></td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </section>
  );
}

function LoanTypeBreakdown({ byLoanType, total }) {
  const max = Math.max(1, ...LOAN_TYPES.map((t) => byLoanType[t] || 0));
  return (
    <section className="card">
      <div className="card-header">
        <div>
          <h2>Applications by loan type</h2>
          <p className="muted small">Count of applications per product</p>
        </div>
      </div>
      <ul className="hbars">
        {LOAN_TYPES.map((t) => {
          const count = byLoanType[t] || 0;
          return (
            <li key={t}>
              <Link to={`/applications?loan_type=${t}`} title={`${label(t)}: ${count} (${pct(count, total)}%)`}>
                <span className="hbar-label">{label(t)}</span>
                <span className="hbar-track">
                  {/* Leave room at the tip for the value label, even on the longest bar. */}
                  <span className="hbar-fill" style={{ width: `calc((100% - 88px) * ${count / max})` }} />
                  <span className="hbar-value">{count}<span className="subtle"> · {pct(count, total)}%</span></span>
                </span>
              </Link>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

function DashboardSkeleton() {
  return (
    <div aria-busy="true" aria-label="Loading overview">
      <div className="stats">
        {[0, 1, 2, 3].map((i) => (
          <div key={i} className="card stat">
            <Skeleton width="50%" /><Skeleton width="70%" height={26} style={{ marginTop: 14 }} />
          </div>
        ))}
      </div>
      <div className="grid-2"><div className="card" style={{ height: 300 }} /><div className="card" style={{ height: 300 }} /></div>
    </div>
  );
}

export default function Dashboard() {
  const [summary, setSummary] = useState(null);
  const [error, setError] = useState('');
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(() => {
    setError('');
    setRefreshing(true);
    dashboardApi.summary()
      .then(setSummary)
      .catch((err) => setError(errorMessage(err)))
      .finally(() => setRefreshing(false));
  }, []);

  useEffect(load, [load]);

  const header = (
    <PageHeader
      title="Overview"
      description="Portfolio health across every application."
      actions={(
        <button onClick={load} disabled={refreshing}>
          <RefreshCw size={15} strokeWidth={1.75} className={refreshing ? 'spin' : ''} aria-hidden />Refresh
        </button>
      )}
    />
  );

  if (!summary) {
    return <>{header}{error ? <Alert>{error}</Alert> : <DashboardSkeleton />}</>;
  }

  const total = summary.total_applications;
  const s = summary.by_status;
  const decided = (s.approved || 0) + (s.disbursed || 0) + (s.rejected || 0);
  const approvedCount = (s.approved || 0) + (s.disbursed || 0);

  return (
    <>
      {header}
      {error && <Alert>{error}</Alert>}
      <div className={refreshing ? 'is-refreshing' : ''}>
        <div className="stats">
          <StatTile title="Total applications" value={total.toLocaleString('en-IN')} detail="All statuses" />
          <StatTile title="Amount requested" value={formatINRCompact(summary.total_amount_requested)}
            fullValue={formatINR(summary.total_amount_requested)} detail={formatINR(summary.total_amount_requested)} />
          <StatTile title="Awaiting decision" value={((s.submitted || 0) + (s.under_review || 0)).toLocaleString('en-IN')}
            detail={`${s.submitted || 0} submitted · ${s.under_review || 0} in review`} />
          <StatTile title="Approval rate" value={decided ? `${pct(approvedCount, decided)}%` : '—'}
            detail={decided ? `${approvedCount} of ${decided} decided` : 'No decisions yet'} />
        </div>

        {total === 0 ? (
          <div className="card">
            <EmptyState icon={Inbox} title="Nothing to report yet"
              action={<Link to="/applications/new" className="button primary"><FilePlus2 size={16} aria-hidden />New application</Link>}>
              Metrics appear once the first application is submitted.
            </EmptyState>
          </div>
        ) : (
          <div className="grid-2">
            <StatusDistribution byStatus={s} total={total} />
            <LoanTypeBreakdown byLoanType={summary.by_loan_type} total={total} />
          </div>
        )}
      </div>
    </>
  );
}
