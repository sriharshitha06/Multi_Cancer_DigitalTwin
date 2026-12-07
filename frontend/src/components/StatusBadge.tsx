import React from 'react';

export const StatusBadge: React.FC<{ status: string; label?: string }> = ({ status, label }) => {
  const norm = status.toLowerCase();
  let cls = 'bg-slate-100 text-slate-700 border-slate-200';
  if (norm.includes('approved') || norm === 'trained' || norm === 'predicted' || norm === 'available' || norm === 'ingested') {
    cls = 'bg-emerald-50 text-emerald-700 border-emerald-200';
  } else if (norm.includes('pending') || norm.includes('demonstration') || norm.includes('not_trained') || norm.includes('not_run')) {
    cls = 'bg-amber-50 text-amber-800 border-amber-200';
  } else if (norm.includes('error') || norm.includes('unavailable') || norm === 'high' || norm.includes('rejected')) {
    cls = 'bg-rose-50 text-rose-700 border-rose-200';
  } else if (norm === 'processed' || norm === 'moderate') {
    cls = 'bg-sky-50 text-sky-700 border-sky-200';
  }

  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border ${cls}`}>
      {label || status}
    </span>
  );
};
