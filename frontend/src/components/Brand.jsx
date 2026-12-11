export default function Brand({ inverse = false }) {
  return (
    <span className={`brand${inverse ? ' brand-inverse' : ''}`}>
      <svg className="brand-mark" viewBox="0 0 28 28" aria-hidden>
        <rect width="28" height="28" rx="7" />
        <path d="M8 19.5h12M8 15h8M8 10.5h12" />
      </svg>
      <span className="brand-name">
        LAMS<span className="brand-sub">Loan applications</span>
      </span>
    </span>
  );
}
