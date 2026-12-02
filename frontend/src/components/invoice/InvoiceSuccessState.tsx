import { currencyPrefix } from '../../utils/currency';
import React from 'react';
import { motion } from 'framer-motion';
import { CheckCircle2, Plus, Receipt } from 'lucide-react';
import { Link } from 'react-router-dom';
import { useLanguage } from '../../context/LanguageContext';
import { CalculationStatus, ReviewStatus } from '../../types';
import { CalculationBadge, ReviewBadge } from '../common/Badge';

interface InvoiceSuccessStateProps {
  amount?: number;
  vendorName?: string;
  invoiceDate?: string;
  currency?: string;
  calculationStatus?: CalculationStatus;
  reviewStatus?: ReviewStatus;
  onUploadAnother: () => void;
}

export const InvoiceSuccessState: React.FC<InvoiceSuccessStateProps> = ({
  amount = 0,
  vendorName = 'Vendor',
  invoiceDate,
  currency = 'INR',
  calculationStatus,
  reviewStatus,
  onUploadAnother,
}) => {
  const { t } = useLanguage();
  const currencySymbol = currencyPrefix(currency);

  return (
    <motion.div
      initial={{ opacity: 0, scale: 0.95 }}
      animate={{ opacity: 1, scale: 1 }}
      className="max-w-md mx-auto w-full bg-white rounded-2xl border border-slate-200 p-8 shadow-sm text-center space-y-6"
    >
      {/* Animated Checkmark Bubble */}
      <motion.div
        initial={{ scale: 0 }}
        animate={{ scale: 1 }}
        transition={{ type: 'spring', damping: 14, stiffness: 200, delay: 0.1 }}
        className="w-16 h-16 rounded-full bg-emerald-100 text-emerald-600 flex items-center justify-center mx-auto shadow-inner"
      >
        <CheckCircle2 className="w-10 h-10" />
      </motion.div>

      {/* Header Text */}
      <div className="space-y-1">
        <h3 className="text-xl font-bold text-slate-900 tracking-tight">
          {t.invoiceSavedSuccessfully}
        </h3>
        <p className="text-xs text-slate-500">
          {t.invoiceSavedDesc}
        </p>
      </div>

      {/* Invoice Snapshot Card */}
      <div className="bg-slate-50 p-4 rounded-xl border border-slate-100 space-y-2.5">
        <div className="text-2xl font-bold text-slate-900 font-mono">
          {currencySymbol}
          {amount.toLocaleString('en-IN', { minimumFractionDigits: 2 })}
        </div>
        <div className="text-xs text-slate-600 font-semibold">
          {vendorName} {invoiceDate ? `· ${invoiceDate}` : ''}
        </div>
        <div className="pt-2 border-t border-slate-200/60 flex flex-wrap items-center justify-center gap-1.5">
          {calculationStatus && <CalculationBadge status={calculationStatus} />}
          {reviewStatus && <ReviewBadge status={reviewStatus} />}
          {!calculationStatus && !reviewStatus && (
            <span className="text-[11px] text-emerald-800 font-semibold">✓ {t.savedToInvoices}</span>
          )}
        </div>
      </div>

      {/* Primary Actions: Exactly Two Choices */}
      <div className="space-y-2.5 pt-2">
        <Link
          to="/invoices"
          className="w-full py-3 px-4 bg-ink hover:bg-stone-700 text-white font-semibold text-xs rounded-full shadow-pop flex items-center justify-center gap-2 transition"
        >
          <Receipt className="w-4 h-4" />
          <span>{t.viewAllInvoices}</span>
        </Link>

        <button
          type="button"
          onClick={onUploadAnother}
          className="w-full py-2.5 px-4 bg-white border border-slate-200 hover:bg-slate-50 text-slate-700 font-semibold text-xs rounded-xl flex items-center justify-center gap-2 transition"
        >
          <Plus className="w-4 h-4" />
          <span>{t.uploadAnotherInvoice}</span>
        </button>
      </div>
    </motion.div>
  );
};
