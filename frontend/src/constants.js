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

export const label = (value) =>
  (value || '').replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase());

const inr = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 });
export const formatINR = (amount) => inr.format(amount || 0);

export const formatDate = (iso) =>
  iso ? new Date(iso).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' }) : '-';
