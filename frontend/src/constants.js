export const STATUSES = ['submitted', 'under_review', 'approved', 'rejected', 'disbursed'];
export const LOAN_TYPES = ['personal', 'home', 'auto'];
export const DOC_TYPES = ['id_proof', 'income_proof', 'bank_statement', 'property_docs', 'employment_letter'];
export const EMPLOYMENT_STATUSES = ['salaried', 'self_employed', 'unemployed'];

export const NEXT_STATUSES = {
  submitted: ['under_review'],
  under_review: ['approved', 'rejected'],
  approved: ['disbursed'],
  rejected: [],
  disbursed: [],
};

// Mandatory documents per loan type (user manual §4; mirrors the Phase 5 compliance checker).
export const REQUIRED_DOCS = {
  personal: ['id_proof', 'income_proof', 'bank_statement'],
  home: ['id_proof', 'income_proof', 'bank_statement', 'property_docs', 'employment_letter'],
  auto: ['id_proof', 'income_proof', 'bank_statement'],
};

export const AMOUNT_MIN = 10000;
export const AMOUNT_MAX = 10000000;
export const TENURE_MIN = 6;
export const TENURE_MAX = 360;

export const label = (value) =>
  (value || '').replace(/_/g, ' ').replace(/^\w/, (c) => c.toUpperCase()).replace(/^Id\b/, 'ID');

const inr = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 });
export const formatINR = (amount) => inr.format(amount || 0);

const trimZeros = (n) => n.toFixed(2).replace(/\.?0+$/, '');

/** Indian-style compact amount: ₹85,000 · ₹12.5 L · ₹1.25 Cr. */
export function formatINRCompact(amount) {
  const value = amount || 0;
  if (value >= 1e7) return `₹${trimZeros(value / 1e7)} Cr`;
  if (value >= 1e5) return `₹${trimZeros(value / 1e5)} L`;
  return formatINR(value);
}

/** Spoken form for helper text: "12.5 lakh", "1.25 crore". */
export function amountInWords(amount) {
  if (!amount) return '';
  if (amount >= 1e7) return `${trimZeros(amount / 1e7)} crore`;
  if (amount >= 1e5) return `${trimZeros(amount / 1e5)} lakh`;
  if (amount >= 1e3) return `${trimZeros(amount / 1e3)} thousand`;
  return '';
}

export function formatTenure(months) {
  const m = Number(months);
  if (!m) return '';
  const years = Math.floor(m / 12);
  const rest = m % 12;
  if (!years) return `${m} months`;
  return [`${years} yr${years > 1 ? 's' : ''}`, rest ? `${rest} mo` : ''].filter(Boolean).join(' ');
}

export const formatDate = (iso) =>
  iso ? new Date(iso).toLocaleString('en-IN', { day: 'numeric', month: 'short', year: 'numeric', hour: 'numeric', minute: '2-digit' }) : '—';

export const formatDay = (iso) =>
  iso ? new Date(iso).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' }) : '—';
