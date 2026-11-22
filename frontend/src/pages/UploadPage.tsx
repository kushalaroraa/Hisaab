import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useLanguage } from '../context/LanguageContext';
import { UploadCloud, Camera, AlertCircle } from 'lucide-react';
import { CameraCapture } from '../components/invoice/CameraCapture';
import { AnimatedProcessing } from '../components/invoice/AnimatedProcessing';
import { InvoiceSummaryCard } from '../components/invoice/InvoiceSummaryCard';
import { InvoiceSuccessState } from '../components/invoice/InvoiceSuccessState';
import { Invoice } from '../types';
import { invoiceApi } from '../services/api';

export const UploadPage: React.FC = () => {
  const { t } = useLanguage();
  const navigate = useNavigate();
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

  const handleConfirmVerified = async () => {
    if (!createdInvoice) return;
    try {
      await invoiceApi.confirmReview(createdInvoice.id);
    } catch {
      // offline fallback
    }
    setUploadState('SUCCESS');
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
          onSaveDraft={() => setUploadState('SUCCESS')}
          onDelete={() => setUploadState('UPLOAD')}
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
        <h1 className="text-2xl font-extrabold text-slate-900 tracking-tight">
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
        className="bg-white rounded-3xl border-2 border-dashed border-emerald-200 hover:border-emerald-500 hover:bg-emerald-50/20 p-8 sm:p-12 text-center transition cursor-pointer flex flex-col items-center justify-center shadow-xs"
      >
        <div className="w-16 h-16 rounded-2xl bg-emerald-50 text-emerald-600 flex items-center justify-center mb-4">
          <UploadCloud className="w-8 h-8" />
        </div>

        <h3 className="font-bold text-slate-800 text-base mb-1">
          {t.dragDropText}
        </h3>
        <p className="text-xs text-slate-500 max-w-xs mb-6">
          {t.supportedFormats}
        </p>

        <div className="flex flex-wrap items-center justify-center gap-3">
          <label className="px-5 py-2.5 bg-emerald-600 hover:bg-emerald-700 text-white font-semibold text-xs rounded-xl cursor-pointer shadow-sm transition">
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
            className="px-5 py-2.5 bg-white border border-slate-200 hover:bg-slate-100 text-slate-700 font-semibold text-xs rounded-xl flex items-center gap-2 transition"
          >
            <Camera className="w-4 h-4 text-emerald-600" />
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
