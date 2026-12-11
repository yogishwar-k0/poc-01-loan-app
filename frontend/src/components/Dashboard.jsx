import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { dashboardApi, errorMessage } from '../services/api';
import { LOAN_TYPES, STATUSES, formatINR, label } from '../constants';

function Breakdown({ title, counts, keys, total, linkParam }) {
  return (
    <section className="card">
      <div className="card-header"><h3>{title}</h3></div>
      <ul className="breakdown">
        {keys.map((key) => {
          const count = counts[key] || 0;
          const pct = total ? Math.round((count / total) * 100) : 0;
          return (
            <li key={key}>
              <Link to={`/applications?${linkParam}=${key}`}>
                <span>{label(key)}</span>
                <div className="bar"><div className={`bar-fill fill-${key}`} style={{ width: `${pct}%` }} /></div>
                <span className="num">{count}</span>
              </Link>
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
  const s = summary.by_status;
  const metrics = [
    { label: 'Total applications', value: total },
    { label: 'Amount requested', value: formatINR(summary.total_amount_requested) },
    { label: 'Awaiting decision', value: (s.submitted || 0) + (s.under_review || 0) },
    { label: 'Approved & disbursed', value: (s.approved || 0) + (s.disbursed || 0) },
  ];

  return (
    <>
      <div className="page-header">
        <div>
          <h2>Dashboard</h2>
          <p className="muted">Portfolio overview across all applications.</p>
        </div>
        <button onClick={load}>Refresh</button>
      </div>
      <div className="metrics">
        {metrics.map((m) => (
          <div key={m.label} className="card metric">
            <div className="metric-label">{m.label}</div>
            <div className="metric-value">{m.value}</div>
          </div>
        ))}
      </div>
      <div className="grid-2">
        <Breakdown title="By status" counts={summary.by_status} keys={STATUSES} total={total} linkParam="status" />
        <Breakdown title="By loan type" counts={summary.by_loan_type} keys={LOAN_TYPES} total={total} linkParam="loan_type" />
      </div>
    </>
  );
}
