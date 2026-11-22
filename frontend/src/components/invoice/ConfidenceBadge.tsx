import React from 'react';

export const ConfidenceBadge: React.FC<{ score?: number; label?: string }> = ({ score, label }) => {
  if (score === undefined || score === null) return null;

  const percentage = Math.round(score * 100);
  let color = 'bg-emerald-50 text-emerald-700 border-emerald-200';
  let dotColor = 'bg-emerald-500';

  if (score < 0.7) {
    color = 'bg-rose-50 text-rose-700 border-rose-200';
    dotColor = 'bg-rose-500';
  } else if (score < 0.85) {
    color = 'bg-amber-50 text-amber-700 border-amber-200';
    dotColor = 'bg-amber-500';
  }

  return (
    <span
      className={`inline-flex items-center gap-1 px-1.5 py-0.5 rounded text-[10px] font-mono font-medium border ${color}`}
      title={`${percentage}% OCR Confidence`}
    >
      <span className={`w-1.5 h-1.5 rounded-full ${dotColor}`}></span>
      {label && <span className="font-sans text-[10px]">{label}:</span>}
      {percentage}%
    </span>
  );
};
