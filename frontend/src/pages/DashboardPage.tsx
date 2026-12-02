import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { useLanguage } from '../context/LanguageContext';
import {
  UploadCloud,
  Camera,
  AlertTriangle,
  ArrowRight,
} from 'lucide-react';
import { Invoice, DashboardStats } from '../types';
import { CalculationBadge, ReviewBadge, DemoBadge } from '../components/common/Badge';
import { CameraCapture } from '../components/invoice/CameraCapture';
import { AnimatedProcessing } from '../components/invoice/AnimatedProcessing';
import { InvoiceSummaryCard, buildInvoiceUpdatePayload } from '../components/invoice/InvoiceSummaryCard';
import { InvoiceSuccessState } from '../components/invoice/InvoiceSuccessState';
import { analyticsApi, invoiceApi } from '../services/api';
import { formatMoney } from '../utils/currency';

export const DashboardPage: React.FC = () => {
  const { t } = useLanguage();
  const [invoices, setInvoices] = useState<Invoice[]>([]);
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [includeDemo] = useState(true);
  const [isCameraOpen, setIsCameraOpen] = useState(false);

  // In-dashboard processing state
  const [uploadState, setUploadState] = useState<'IDLE' | 'PROCESSING' | 'REVIEW' | 'SUCCESS'>('IDLE');
  const [currentInvoice, setCurrentInvoice] = useState<Invoice | null>(null);
  const [processingFile, setProcessingFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [isBackendDone, setIsBackendDone] = useState(false);

  useEffect(() => {
    loadDashboardData();
  }, [includeDemo]);

  const loadDashboardData = async () => {
    try {
      const [listData, statsData] = await Promise.all([
        invoiceApi.list({ include_demo: includeDemo }),
        analyticsApi.getStats(includeDemo),
      ]);
      setInvoices(listData || []);
      setStats(statsData || null);
    } catch {
      setInvoices([]);
      setStats(null);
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

  const handleConfirmVerified = async (updated: Invoice) => {
    const confirmed = await invoiceApi.confirmReview(
      updated.id,
      buildInvoiceUpdatePayload(updated)
    );
    setCurrentInvoice(confirmed);
    setUploadState('SUCCESS');
    await loadDashboardData();
  };

  const handleSaveDraft = async (updated: Invoice) => {
    const saved = await invoiceApi.update(updated.id, buildInvoiceUpdatePayload(updated));
    setCurrentInvoice(saved);
    setUploadState('SUCCESS');
    await loadDashboardData();
  };

  const handleDeleteCurrent = async () => {
    if (!currentInvoice) return;
    await invoiceApi.delete(currentInvoice.id);
    setCurrentInvoice(null);
    setProcessingFile(null);
    setPreviewUrl(null);
    setUploadState('IDLE');
    await loadDashboardData();
  };

  // Filtered statistics backed by live server data
  const displayInvoices = includeDemo ? invoices : invoices.filter((i) => !i.is_demo);
  const mathDiscrepancies = displayInvoices.filter((i) => i.calculation_status === 'MATH_DISCREPANCY');
  const pendingReviewCount =
    stats?.pending_review_count ?? displayInvoices.filter((i) => i.review_status === 'PENDING_REVIEW').length;
  const verifiedCount =
    stats?.verified_count ?? displayInvoices.filter((i) => i.review_status === 'HUMAN_CONFIRMED').length;
  const totalInvoicesCount = stats?.total_invoices ?? displayInvoices.length;
  const totalSpend =
    stats?.total_expenditure ?? displayInvoices.reduce((sum, i) => sum + (i.grand_total || 0), 0);

  // If user is currently uploading or reviewing right inside Dashboard:
  if (uploadState === 'PROCESSING') {
    return (
      <div className="py-8">
        <AnimatedProcessing
          previewUrl={previewUrl}
          filename={processingFile?.name}
          isBackendDone={isBackendDone}
          onComplete={() => {
            loadDashboardData();
            setUploadState('REVIEW');
          }}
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
          onSaveDraft={handleSaveDraft}
          onDelete={handleDeleteCurrent}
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
          calculationStatus={currentInvoice.calculation_status}
          reviewStatus={currentInvoice.review_status}
          onUploadAnother={() => {
            setCurrentInvoice(null);
            setProcessingFile(null);
            setPreviewUrl(null);
            setUploadState('IDLE');
            loadDashboardData();
          }}
        />
      </div>
    );
  }

  return (
    <div className="space-y-8 max-w-5xl mx-auto">
      {/* 1. Welcoming Hero Upload Zone */}
      <div className="pop-card relative overflow-hidden grid-paper bg-white/80">
        {/* floating stickers */}
        <span aria-hidden className="absolute left-5 top-5 text-3xl animate-floaty" style={{ ['--r' as any]: '-12deg' }}>⭐</span>
        <span aria-hidden className="absolute right-8 top-8 text-2xl animate-floaty hidden sm:block" style={{ ['--r' as any]: '10deg', animationDelay: '1s' }}>🧾</span>
        <span aria-hidden className="absolute right-[18%] bottom-16 text-xl animate-floaty hidden sm:block" style={{ ['--r' as any]: '-8deg', animationDelay: '2s' }}>✨</span>

        <div className="px-6 sm:px-10 pt-10 pb-6 text-center space-y-4">
          <span className="inline-block text-[11px] font-mono font-bold uppercase tracking-widest text-ink bg-blush-200 border-2 border-ink px-3 py-1 rounded-full -rotate-2">
            {t.heroBadge}
          </span>
          <h1 className="font-display font-extrabold text-ink tracking-tight leading-[0.95] text-4xl sm:text-6xl">
            {t.heroTitle}
          </h1>
          <p className="text-xs sm:text-sm text-stone-600 leading-relaxed max-w-md mx-auto">
            {t.heroSubtitle}
          </p>
        </div>

        {/* Drag and Drop Zone */}
        <div className="px-6 sm:px-10 pb-10">
          <div
            onDrop={handleDrop}
            onDragOver={(e) => e.preventDefault()}
            className="border-2 border-dashed border-ink bg-sky-100/70 hover:bg-sky-100 rounded-3xl p-6 sm:p-8 text-center transition cursor-pointer flex flex-col items-center justify-center max-w-lg mx-auto"
          >
            <div className="w-12 h-12 rounded-2xl bg-white border-2 border-ink text-ink flex items-center justify-center mb-3 shadow-pop">
              <UploadCloud className="w-6 h-6" />
            </div>

            <div className="text-xs sm:text-sm font-bold text-ink mb-1">
              {t.dragDropText}
            </div>
            <div className="text-[11px] text-stone-500 mb-4">
              {t.supportedFormats}
            </div>

            <div className="flex flex-wrap items-center justify-center gap-2.5">
              <label className="pop-btn px-5 py-2 text-xs cursor-pointer shadow-pop hover:bg-stone-700">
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
                className="px-5 py-2 bg-white border-2 border-ink hover:bg-butter-100 text-ink font-semibold text-xs rounded-full flex items-center gap-1.5 shadow-pop transition"
              >
                <Camera className="w-3.5 h-3.5" />
                <span>{t.useCamera}</span>
              </button>
            </div>
          </div>
        </div>

        {/* marquee */}
        <div className="marquee-strip" aria-hidden>
          <div className="marquee-track">
            {Array.from({ length: 12 }).map((_, i) => (
              <span key={i} className="px-4">Paper in ✦ Hisaab sorted ✦ Scan · Check · Done ✦</span>
            ))}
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
        <div className="bg-blush-100 p-4 sm:p-5 rounded-3xl border-2 border-ink shadow-pop">
          <div className="text-[11px] font-mono font-bold text-ink/60 uppercase tracking-wider">
            {t.totalExpenses}
          </div>
          <div className="font-display text-3xl font-extrabold text-ink mt-1">
            {formatMoney(totalSpend, displayInvoices.every((i) => (i.currency || 'INR') === (displayInvoices[0]?.currency || 'INR')) ? displayInvoices[0]?.currency : 'INR', { maximumFractionDigits: 0 })}
          </div>
          <div className="text-[11px] text-ink/60 mt-1">{t.recordedSpend}</div>
        </div>

        <div className="bg-sky-100 p-4 sm:p-5 rounded-3xl border-2 border-ink shadow-pop">
          <div className="text-[11px] font-mono font-bold text-ink/60 uppercase tracking-wider">
            {t.invoicesProcessed}
          </div>
          <div className="font-display text-3xl font-extrabold text-ink mt-1">
            {totalInvoicesCount}
          </div>
          <div className="text-[11px] text-ink/60 mt-1">{t.totalDocuments}</div>
        </div>

        <div className="bg-butter-100 p-4 sm:p-5 rounded-3xl border-2 border-ink shadow-pop">
          <div className="text-[11px] font-mono font-bold text-ink/60 uppercase tracking-wider">
            {t.needsReview}
          </div>
          <div className="font-display text-3xl font-extrabold text-ink mt-1">
            {pendingReviewCount}
          </div>
          <div className="text-[11px] text-ink/60 mt-1">{t.awaitingConfirmation}</div>
        </div>

        <div className="bg-sage-100 p-4 sm:p-5 rounded-3xl border-2 border-ink shadow-pop">
          <div className="text-[11px] font-mono font-bold text-ink/60 uppercase tracking-wider">
            {t.verified}
          </div>
          <div className="font-display text-3xl font-extrabold text-ink mt-1">
            {verifiedCount}
          </div>
          <div className="text-[11px] text-ink/60 mt-1">{t.humanConfirmed}</div>
        </div>
      </div>

      {/* 4. Recent Invoices Section */}
      <div className="bg-white rounded-3xl border-2 border-ink shadow-pop overflow-hidden">
        <div className="p-4 sm:p-5 border-b-2 border-ink bg-butter-100/60 flex items-center justify-between">
          <div>
            <h3 className="font-display font-extrabold text-ink text-lg">{t.recentInvoices}</h3>
            <p className="text-xs text-slate-400 mt-0.5">{t.latestExtractedBills}</p>
          </div>
          <Link
            to="/invoices"
            className="text-xs font-bold text-ink underline decoration-blush-400 decoration-2 underline-offset-4 flex items-center gap-1"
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
                <div className="w-9 h-9 rounded-full bg-blush-200 border-2 border-ink text-ink font-bold flex items-center justify-center flex-shrink-0 text-xs">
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
                    {formatMoney(inv.grand_total, inv.currency)}
                  </div>
                  <div className="mt-1 flex flex-wrap items-center justify-end gap-1">
                    <CalculationBadge status={inv.calculation_status} />
                    <ReviewBadge status={inv.review_status} />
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
