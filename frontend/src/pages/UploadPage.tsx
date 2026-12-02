import React, { useState } from 'react';
import { useLanguage } from '../context/LanguageContext';
import { UploadCloud, Camera, AlertCircle } from 'lucide-react';
import { CameraCapture } from '../components/invoice/CameraCapture';
import { AnimatedProcessing } from '../components/invoice/AnimatedProcessing';
import { InvoiceSummaryCard, buildInvoiceUpdatePayload } from '../components/invoice/InvoiceSummaryCard';
import { InvoiceSuccessState } from '../components/invoice/InvoiceSuccessState';
import { Invoice } from '../types';
import { invoiceApi } from '../services/api';

export const UploadPage: React.FC = () => {
  const { t } = useLanguage();
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [isCameraOpen, setIsCameraOpen] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const [uploadState, setUploadState] = useState<'UPLOAD' | 'PROCESSING' | 'REVIEW' | 'SUCCESS'>('UPLOAD');
  const [createdInvoice, setCreatedInvoice] = useState<Invoice | null>(null);
  const [isBackendDone, setIsBackendDone] = useState(false);

  const handleFileSelect = async (file: File) => {
    if (file.size > 15 * 1024 * 1024) {
      setErrorMessage('File size exceeds the 15MB limit. Please choose a smaller document.');
      return;
    }

    setErrorMessage(null);
    setSelectedFile(file);
    if (file.type.startsWith('image/')) {
      setPreviewUrl(URL.createObjectURL(file));
    } else {
      setPreviewUrl(null);
    }

    setUploadState('PROCESSING');
    setIsBackendDone(false);

    try {
      const result = await invoiceApi.upload(file);
      setCreatedInvoice(result);
      setIsBackendDone(true);
    } catch (err: any) {
      console.error('Backend upload failed:', err);
      const detail = err?.response?.data?.detail;
      const errorMsg = typeof detail === 'string'
        ? detail
        : (Array.isArray(detail)
            ? detail.map((d: any) => (d.loc && d.loc.length > 1 ? `${d.loc.slice(1).join('.')}: ${d.msg}` : d.msg)).join(', ')
            : (err?.message || 'Failed to process document. Please upload a clear PDF or image.'));
      setErrorMessage(errorMsg);
      setUploadState('UPLOAD');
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
    setCreatedInvoice(confirmed);
    setUploadState('SUCCESS');
  };

  const handleSaveDraft = async (updated: Invoice) => {
    const saved = await invoiceApi.update(updated.id, buildInvoiceUpdatePayload(updated));
    setCreatedInvoice(saved);
    setUploadState('SUCCESS');
  };

  const handleDelete = async () => {
    if (!createdInvoice) return;
    await invoiceApi.delete(createdInvoice.id);
    setSelectedFile(null);
    setPreviewUrl(null);
    setCreatedInvoice(null);
    setUploadState('UPLOAD');
  };

  if (uploadState === 'PROCESSING') {
    return (
      <div className="py-8">
        <AnimatedProcessing
          previewUrl={previewUrl}
          filename={selectedFile?.name}
          isBackendDone={isBackendDone}
          onComplete={() => setUploadState('REVIEW')}
        />
      </div>
    );
  }

  if (uploadState === 'REVIEW' && createdInvoice) {
    return (
      <div className="py-6">
        <InvoiceSummaryCard
          invoice={createdInvoice}
          onConfirmVerified={handleConfirmVerified}
          onSaveDraft={handleSaveDraft}
          onDelete={handleDelete}
        />
      </div>
    );
  }

  if (uploadState === 'SUCCESS' && createdInvoice) {
    return (
      <div className="py-12">
        <InvoiceSuccessState
          amount={createdInvoice.grand_total || 0}
          vendorName={createdInvoice.vendor_name || t.vendorUnnamed}
          invoiceDate={createdInvoice.invoice_date}
          currency={createdInvoice.currency}
          calculationStatus={createdInvoice.calculation_status}
          reviewStatus={createdInvoice.review_status}
          onUploadAnother={() => {
            setSelectedFile(null);
            setPreviewUrl(null);
            setCreatedInvoice(null);
            setUploadState('UPLOAD');
          }}
        />
      </div>
    );
  }

  return (
    <div className="max-w-2xl mx-auto space-y-6">
      <div className="text-center space-y-2">
        <h1 className="font-display text-4xl sm:text-5xl font-extrabold text-ink tracking-tight">
          {t.navScanInvoice}
        </h1>
        <p className="text-xs sm:text-sm text-slate-500 max-w-sm mx-auto">
          {t.heroSubtitle}
        </p>
      </div>

      {errorMessage && (
        <div className="p-3.5 bg-rose-50 border border-rose-200 rounded-xl text-xs text-rose-800 flex items-center gap-2">
          <AlertCircle className="w-4 h-4 text-rose-600 flex-shrink-0" />
          <span>{errorMessage}</span>
        </div>
      )}

      {/* Main Upload Drop Area */}
      <div
        onDrop={handleDrop}
        onDragOver={(e) => e.preventDefault()}
        className="bg-sky-100/70 hover:bg-sky-100 rounded-3xl border-2 border-dashed border-ink p-8 sm:p-12 text-center transition cursor-pointer flex flex-col items-center justify-center shadow-pop"
      >
        <div className="w-16 h-16 rounded-2xl bg-white border-2 border-ink text-ink shadow-pop flex items-center justify-center mb-4">
          <UploadCloud className="w-8 h-8" />
        </div>

        <h3 className="font-bold text-slate-800 text-base mb-1">
          {t.dragDropText}
        </h3>
        <p className="text-xs text-slate-500 max-w-xs mb-6">
          {t.supportedFormats}
        </p>

        <div className="flex flex-wrap items-center justify-center gap-3">
          <label className="px-5 py-2.5 bg-ink hover:bg-stone-700 text-white font-semibold text-xs rounded-full cursor-pointer shadow-pop transition">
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
            className="px-5 py-2.5 bg-white border-2 border-ink hover:bg-butter-100 text-ink font-semibold text-xs rounded-full shadow-pop flex items-center gap-2 transition"
          >
            <Camera className="w-4 h-4" />
            {t.useCamera}
          </button>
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
