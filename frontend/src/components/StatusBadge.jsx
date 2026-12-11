import { Banknote, CheckCircle2, Clock3, Send, XCircle } from 'lucide-react';
import { label } from '../constants';

// Colour is never the only carrier of status: each one has its own icon and text label.
export const STATUS_ICONS = {
  submitted: Send,
  under_review: Clock3,
  approved: CheckCircle2,
  rejected: XCircle,
  disbursed: Banknote,
};

export default function StatusBadge({ status }) {
  const Icon = STATUS_ICONS[status];
  return (
    <span className={`badge badge-${status}`}>
      {Icon && <Icon size={13} strokeWidth={2.25} aria-hidden />}
      {label(status)}
    </span>
  );
}
