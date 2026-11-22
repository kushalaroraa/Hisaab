import React, { useState, useEffect } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useLanguage } from '../context/LanguageContext';
import {
  UploadCloud,
  Camera,
  AlertTriangle,
  Receipt,
  FileText,
  Clock,
  ArrowRight,
  ShieldCheck,
  CheckCircle2,
  TrendingUp,
} from 'lucide-react';
import { Invoice } from '../types';
import { CalculationBadge, ReviewBadge, DemoBadge } from '../components/common/Badge';
import { CameraCapture } from '../components/invoice/CameraCapture';
import { AnimatedProcessing } from '../components/invoice/AnimatedProcessing';
import { InvoiceSummaryCard } from '../components/invoice/InvoiceSummaryCard';
import { InvoiceSuccessState } from '../components/invoice/InvoiceSuccessState';
import { invoiceApi } from '../services/api';

export const DashboardPage: React.FC = () => {
  const { t } = useLanguage();
  const navigate = useNavigate();
  const [invoices, setInvoices] = useState<Invoice[]>([]);
  const [includeDemo, setIncludeDemo] = useState(true);
  const [isCameraOpen, setIsCameraOpen] = useState(false);

  // In-dashboard processing state
  const [uploadState, setUploadState] = useState<'IDLE' | 'PROCESSING' | 'REVIEW' | 'SUCCESS'>('IDLE');
  const [currentInvoice, setCurrentInvoice] = useState<Invoice | null>(null);
  const [processingFile, setProcessingFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [isBackendDone, setIsBackendDone] = useState(false);

  useEffect(() => {
    loadInvoices();
  }, [includeDemo]);

  const loadInvoices = async () => {
    try {
      const data = await invoiceApi.list({ include_demo: includeDemo });
      setInvoices(data || []);
    } catch {
      setInvoices([]);
    }
  };

  const handleFileSelect = async (file: File) => {
    setProcessingFile(file);
    if (file.type.startsWith('image/')) {
      setPreviewUrl(URL.createObjectURL(file));
    } else {
      setPreviewUrl(null);
    }
    setUploadState('PROCESSING');
    setIsBackendDone(false);

    try {
      const created = await invoiceApi.upload(file);
      setCurrentInvoice(created);
      setIsBackendDone(true);
    } catch (err: any) {
      console.error('Backend upload failed:', err);
      const detail = err?.response?.data?.detail;
      const errorMsg = typeof detail === 'string'
        ? detail
        : (Array.isArray(detail)
            ? detail.map((d: any) => (d.loc && d.loc.length > 1 ? `${d.loc.slice(1).join('.')}: ${d.msg}` : d.msg)).join(', ')
            : (err?.message || 'Failed to process document. Please try a different PDF or image.'));
      alert(errorMsg);
      setUploadState('IDLE');
    }
  };

  const handleDrop = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleFileSelect(e.dataTransfer.files[0]);
    }
  };

  const handleConfirmVerified = async () => {
    if (!currentInvoice) return;
    try {
      await invoiceApi.confirmReview(currentInvoice.id);
    } catch {
      // offline fallback
    }
    setUploadState('SUCCESS');
    loadInvoices();
  };

  // Filtered statistics
  const displayInvoices = includeDemo ? invoices : invoices.filter((i) => !i.is_demo);
  const mathDiscrepancies = displayInvoices.filter((i) => i.calculation_status === 'MATH_DISCREPANCY');
  const pendingReviews = displayInvoices.filter((i) => i.review_status === 'PENDING_REVIEW');
  const verifiedInvoices = displayInvoices.filter((i) => i.review_status === 'HUMAN_CONFIRMED');
  const totalSpend = displayInvoices.reduce((sum, i) => sum + (i.grand_total || 0), 0);

  // If user is currently uploading or reviewing right inside Dashboard:
  if (uploadState === 'PROCESSING') {
    return (
      <div className="py-8">
        <AnimatedProcessing
          previewUrl={previewUrl}
          filename={processingFile?.name}
          isBackendDone={isBackendDone}
          onComplete={() => setUploadState('REVIEW')}
        />
      </div>
    );
  }

  if (uploadState === 'REVIEW' && currentInvoice) {
    return (
      <div className="py-6">
        <InvoiceSummaryCard
          invoice={currentInvoice}
          onConfirmVerified={handleConfirmVerified}
          onSaveDraft={() => {
            setUploadState('SUCCESS');
            loadInvoices();
          }}
          onDelete={() => setUploadState('IDLE')}
        />
      </div>
    );
  }

  if (uploadState === 'SUCCESS' && currentInvoice) {
    return (
      <div className="py-12">
        <InvoiceSuccessState
          amount={currentInvoice.grand_total || 0}
          vendorName={currentInvoice.vendor_name || 'Vendor'}
          invoiceDate={currentInvoice.invoice_date}
          currency={currentInvoice.currency}
          onUploadAnother={() => {
            setCurrentInvoice(null);
            setProcessingFile(null);
            setPreviewUrl(null);
            setUploadState('IDLE');
          }}
        />
      </div>
    );
  }

  return (
    <div className="space-y-8 max-w-5xl mx-auto">
      {/* 1. Welcoming Hero Upload Zone */}
      <div className="bg-white rounded-3xl border border-slate-200/80 p-6 sm:p-10 shadow-sm relative overflow-hidden">
        <div className="max-w-xl mx-auto text-center space-y-3 mb-6">
          <span className="text-xs font-bold text-emerald-800 bg-emerald-50 px-3 py-1 rounded-full border border-emerald-200 tracking-wide uppercase">
            {t.heroBadge}
          </span>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-slate-900 tracking-tight">
            {t.heroTitle}
          </h1>
          <p className="text-xs sm:text-sm text-slate-500 leading-relaxed">
            {t.heroSubtitle}
          </p>
        </div>

        {/* Drag and Drop Zone */}
        <div
          onDrop={handleDrop}
          onDragOver={(e) => e.preventDefault()}
          className="border-2 border-dashed border-emerald-200 hover:border-emerald-500 hover:bg-emerald-50/20 bg-slate-50/60 rounded-2xl p-6 sm:p-8 text-center transition cursor-pointer flex flex-col items-center justify-center max-w-lg mx-auto"
        >
          <div className="w-12 h-12 rounded-2xl bg-emerald-100 text-emerald-700 flex items-center justify-center mb-3 shadow-inner">
            <UploadCloud className="w-6 h-6" />
          </div>

          <div className="text-xs sm:text-sm font-bold text-slate-800 mb-1">
            {t.dragDropText}
          </div>
          <div className="text-[11px] text-slate-400 mb-4">
            {t.supportedFormats}
          </div>

          <div className="flex flex-wrap items-center justify-center gap-2.5">
            <label className="px-4 py-2 bg-emerald-600 hover:bg-emerald-700 text-white font-semibold text-xs rounded-xl cursor-pointer shadow-sm transition">
              {t.browseFiles}
              <input
                type="file"
                accept=".pdf,.jpg,.jpeg,.png,.webp"
                className="hidden"
                onChange={(e) => {
                  if (e.target.files && e.target.files[0]) {
                    handleFileSelect(e.target.files[0]);
                  }
                }}
              />
            </label>

            <button
              type="button"
              onClick={() => setIsCameraOpen(true)}
              className="px-4 py-2 bg-white border border-slate-200 hover:bg-slate-100 text-slate-700 font-semibold text-xs rounded-xl flex items-center gap-1.5 transition"
            >
              <Camera className="w-3.5 h-3.5 text-emerald-600" />
              <span>{t.useCamera}</span>
            </button>
          </div>
        </div>
      </div>

      {/* 2. Needs Attention Section */}
      {mathDiscrepancies.length > 0 && (
        <div className="bg-amber-50/80 border border-amber-200/90 rounded-2xl p-5 sm:p-6 space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <div className="w-7 h-7 rounded-lg bg-amber-200/80 text-amber-900 flex items-center justify-center">
                <AlertTriangle className="w-4 h-4" />
              </div>
              <h3 className="font-bold text-slate-900 text-sm">
                {t.needsAttention} ({mathDiscrepancies.length})
              </h3>
            </div>
            <span className="text-xs text-amber-800 font-semibold hidden sm:block">
              {t.calculationIssueDetected}
            </span>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-1">
            {mathDiscrepancies.slice(0, 2).map((inv) => (
              <div
                key={inv.id}
                className="bg-white p-3.5 rounded-xl border border-amber-200 shadow-xs flex items-center justify-between gap-3"
              >
                <div className="min-w-0">
                  <div className="font-bold text-slate-900 text-xs truncate">
                    {inv.vendor_name || 'Vendor'}
                  </div>
                  <div className="text-[11px] text-amber-700 font-medium">
                    {inv.validation_issues?.[0]?.message || 'Discrepancy detected'}
                  </div>
                </div>

                <Link
                  to={`/invoices/${inv.id}/verify`}
                  className="px-3 py-1.5 bg-amber-600 hover:bg-amber-700 text-white font-semibold text-xs rounded-lg flex-shrink-0 transition"
                >
                  {t.fix}
                </Link>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* 3. Quick Overview Numbers */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 sm:gap-4">
        <div className="bg-white p-4 sm:p-5 rounded-2xl border border-slate-200/70 shadow-xs">
          <div className="text-[11px] font-bold text-slate-400 uppercase tracking-wider">
            {t.totalExpenses}
          </div>
          <div className="text-xl sm:text-2xl font-extrabold text-slate-900 font-mono mt-1">
            ₹{totalSpend.toLocaleString('en-IN', { maximumFractionDigits: 0 })}
          </div>
          <div className="text-[11px] text-slate-400 mt-1">{t.recordedSpend}</div>
        </div>

        <div className="bg-white p-4 sm:p-5 rounded-2xl border border-slate-200/70 shadow-xs">
          <div className="text-[11px] font-bold text-slate-400 uppercase tracking-wider">
            {t.invoicesProcessed}
          </div>
          <div className="text-xl sm:text-2xl font-extrabold text-slate-900 font-mono mt-1">
            {displayInvoices.length}
          </div>
          <div className="text-[11px] text-slate-400 mt-1">{t.totalDocuments}</div>
        </div>

        <div className="bg-white p-4 sm:p-5 rounded-2xl border border-slate-200/70 shadow-xs">
          <div className="text-[11px] font-bold text-slate-400 uppercase tracking-wider">
            {t.needsReview}
          </div>
          <div className="text-xl sm:text-2xl font-extrabold text-amber-600 font-mono mt-1">
            {pendingReviews.length}
          </div>
          <div className="text-[11px] text-slate-400 mt-1">{t.awaitingConfirmation}</div>
        </div>

        <div className="bg-white p-4 sm:p-5 rounded-2xl border border-slate-200/70 shadow-xs">
          <div className="text-[11px] font-bold text-slate-400 uppercase tracking-wider">
            {t.verified}
          </div>
          <div className="text-xl sm:text-2xl font-extrabold text-emerald-600 font-mono mt-1">
            {verifiedInvoices.length}
          </div>
          <div className="text-[11px] text-slate-400 mt-1">{t.humanConfirmed}</div>
        </div>
      </div>

      {/* 4. Recent Invoices Section */}
      <div className="bg-white rounded-2xl border border-slate-200/80 shadow-xs overflow-hidden">
        <div className="p-4 sm:p-5 border-b border-slate-100 flex items-center justify-between">
          <div>
            <h3 className="font-bold text-slate-900 text-sm">{t.recentInvoices}</h3>
            <p className="text-xs text-slate-400 mt-0.5">{t.latestExtractedBills}</p>
          </div>
          <Link
            to="/invoices"
            className="text-xs font-bold text-emerald-700 hover:text-emerald-800 flex items-center gap-1"
          >
            <span>{t.viewAll}</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </div>

        {/* Mobile & Desktop List Cards */}
        <div className="divide-y divide-slate-100">
          {displayInvoices.slice(0, 5).map((inv) => (
            <div
              key={inv.id}
              className="p-4 sm:px-5 hover:bg-slate-50/70 transition flex items-center justify-between gap-3"
            >
              <div className="flex items-center gap-3 min-w-0">
                <div className="w-9 h-9 rounded-xl bg-slate-100 text-slate-700 font-bold flex items-center justify-center flex-shrink-0 text-xs">
                  {inv.vendor_name ? inv.vendor_name.charAt(0).toUpperCase() : 'I'}
                </div>

                <div className="min-w-0">
                  <div className="flex items-center gap-1.5">
                    {/* Preserves raw extracted vendor name exactly as extracted */}
                    <span className="font-bold text-slate-900 text-xs truncate">
                      {inv.vendor_name || t.vendorUnnamed}
                    </span>
                    {inv.is_demo && <DemoBadge />}
                    {inv.is_duplicate && (
                      <span className="px-1.5 py-0.5 bg-amber-50 text-amber-800 border border-amber-200 rounded-full text-[9px] font-bold">
                        Duplicate
                      </span>
                    )}
                  </div>
                  <div className="text-[11px] text-slate-400">
                    {inv.invoice_date || t.notSpecified} {inv.invoice_number ? `· ${inv.invoice_number}` : ''}
                  </div>
                </div>
              </div>

              <div className="flex items-center gap-3">
                <div className="text-right">
                  <div className="font-extrabold text-slate-900 text-xs sm:text-sm font-mono">
                    ₹{(inv.grand_total || 0).toLocaleString('en-IN', { minimumFractionDigits: 2 })}
                  </div>
                  <div className="hidden sm:block">
                    <CalculationBadge status={inv.calculation_status} />
                  </div>
                </div>

                <Link
                  to={`/invoices/${inv.id}/verify`}
                  className="p-1.5 text-slate-400 hover:text-emerald-700 rounded-lg hover:bg-slate-100 transition"
                  title="Review invoice"
                >
                  <ArrowRight className="w-4 h-4" />
                </Link>
              </div>
            </div>
          ))}

          {displayInvoices.length === 0 && (
            <div className="py-12 text-center text-slate-400 text-xs">
              {t.noInvoicesYet}
            </div>
          )}
        </div>
      </div>

      {/* Camera Capture Modal */}
      {isCameraOpen && (
        <CameraCapture
          onCapture={(file) => {
            setIsCameraOpen(false);
            handleFileSelect(file);
          }}
          onCancel={() => setIsCameraOpen(false)}
        />
      )}
    </div>
  );
};
