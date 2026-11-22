import React from 'react';
import { CalculationStatus, ReviewStatus, ProcessingStatus } from '../../types';
import { useLanguage } from '../../context/LanguageContext';
import { CheckCircle2, AlertTriangle, AlertCircle, Clock, ShieldCheck, Tag } from 'lucide-react';

export const CalculationBadge: React.FC<{ status: CalculationStatus }> = ({ status }) => {
  const { t } = useLanguage();

  switch (status) {
    case 'MATH_CONSISTENT':
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
          <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
          {t.badgeConsistent}
        </span>
      );
    case 'MATH_DISCREPANCY':
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-rose-50 text-rose-700 border border-rose-200">
          <AlertTriangle className="w-3.5 h-3.5 text-rose-600" />
          {t.badgeDiscrepancy}
        </span>
      );
    case 'INCOMPLETE_DATA':
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-amber-50 text-amber-700 border border-amber-200">
          <AlertCircle className="w-3.5 h-3.5 text-amber-600" />
          {t.badgeIncomplete}
        </span>
      );
    default:
      return null;
  }
};

export const ReviewBadge: React.FC<{ status: ReviewStatus }> = ({ status }) => {
  const { t } = useLanguage();

  switch (status) {
    case 'HUMAN_CONFIRMED':
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-blue-50 text-blue-700 border border-blue-200">
          <ShieldCheck className="w-3.5 h-3.5 text-blue-600" />
          {t.badgeVerified}
        </span>
      );
    case 'PENDING_REVIEW':
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-slate-100 text-slate-700 border border-slate-200">
          <Clock className="w-3.5 h-3.5 text-slate-500" />
          {t.badgePending}
        </span>
      );
    default:
      return null;
  }
};

export const ProcessingBadge: React.FC<{ status: ProcessingStatus }> = ({ status }) => {
  switch (status) {
    case 'COMPLETED':
      return (
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs font-medium bg-slate-100 text-slate-600">
          Ready
        </span>
      );
    case 'PROCESSING':
      return (
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs font-medium bg-emerald-50 text-emerald-700 animate-pulse">
          Processing...
        </span>
      );
    case 'FAILED':
      return (
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs font-medium bg-rose-100 text-rose-800">
          Failed
        </span>
      );
    default:
      return (
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs font-medium bg-slate-100 text-slate-600">
          Uploaded
        </span>
      );
  }
};

export const DemoBadge: React.FC = () => {
  const { t } = useLanguage();
  return (
    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold tracking-wider bg-violet-100 text-violet-800 border border-violet-200 uppercase">
      <Tag className="w-2.5 h-2.5" />
      {t.badgeDemo}
    </span>
  );
};
