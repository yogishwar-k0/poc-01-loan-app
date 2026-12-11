import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { dashboardApi, errorMessage } from '../services/api';
import { LOAN_TYPES, STATUSES, formatINR, label } from '../constants';

function Breakdown({ title, counts, keys, total, linkParam }) {
  return (
    <section className="card">
      <h3>{title}</h3>
      <ul className="breakdown">
        {keys.map((key) => {
          const count = counts[key] || 0;
          const pct = total ? Math.round((count / total) * 100) : 0;
          return (
            <li key={key}>
              <Link to={`/applications?${linkParam}=${key}`}>{label(key)}</Link>
              <div className="bar"><div className={`bar-fill fill-${key}`} style={{ width: `${pct}%` }} /></div>
              <span className="num">{count}</span>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

export default function Dashboard() {
  const [summary, setSummary] = useState(null);
  const [error, setError] = useState('');

  const load = () => {
    setError('');
    dashboardApi.summary().then(setSummary).catch((err) => setError(errorMessage(err)));
  };

  useEffect(load, []);

  if (error) return <div className="alert error">{error}</div>;
  if (!summary) return <div className="spinner" aria-label="Loading" />;

  const total = summary.total_applications;
  const inPipeline = (summary.by_status.submitted || 0) + (summary.by_status.under_review || 0);

  return (
    <div>
      <div className="page-header">
        <h2>Dashboard</h2>
        <button onClick={load}>Refresh</button>
      </div>
      <div className="metrics">
        <div className="card metric"><span className="metric-label">Total applications</span><span className="metric-value">{total}</span></div>
        <div className="card metric"><span className="metric-label">Total amount requested</span><span className="metric-value">{formatINR(summary.total_amount_requested)}</span></div>
        <div className="card metric"><span className="metric-label">Pending decision</span><span className="metric-value">{inPipeline}</span></div>
        <div className="card metric"><span className="metric-label">Approved + disbursed</span><span className="metric-value">{(summary.by_status.approved || 0) + (summary.by_status.disbursed || 0)}</span></div>
      </div>
      <div className="grid-2">
        <Breakdown title="By status" counts={summary.by_status} keys={STATUSES} total={total} linkParam="status" />
        <Breakdown title="By loan type" counts={summary.by_loan_type} keys={LOAN_TYPES} total={total} linkParam="loan_type" />
      </div>
    </div>
  );
}
