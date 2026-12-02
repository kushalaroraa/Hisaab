import React, { useState, useEffect } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import { useLanguage } from '../context/LanguageContext';
import { ArrowLeft } from 'lucide-react';
import { Invoice } from '../types';
import { InvoiceSummaryCard, buildInvoiceUpdatePayload } from '../components/invoice/InvoiceSummaryCard';
import { InvoiceSuccessState } from '../components/invoice/InvoiceSuccessState';
import { invoiceApi } from '../services/api';

export const VerificationPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { t } = useLanguage();

  const [invoice, setInvoice] = useState<Invoice | null>(null);
  const [isDone, setIsDone] = useState(false);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    loadInvoice();
  }, [id]);

  const loadInvoice = async () => {
    setIsLoading(true);
    if (!id) return;
    try {
      const data = await invoiceApi.getById(id);
      setInvoice(data);
    } catch {
      setInvoice(null);
    } finally {
      setIsLoading(false);
    }
  };

  const handleConfirmVerified = async (updated: Invoice) => {
    const confirmed = await invoiceApi.confirmReview(
      updated.id,
      buildInvoiceUpdatePayload(updated)
    );
    setInvoice(confirmed);
    setIsDone(true);
  };

  const handleSaveDraft = async (updated: Invoice) => {
    const saved = await invoiceApi.update(updated.id, buildInvoiceUpdatePayload(updated));
    setInvoice(saved);
    setIsDone(true);
  };

  const handleDelete = async () => {
    if (!invoice) return;
    await invoiceApi.delete(invoice.id);
    navigate('/invoices');
  };

  if (isLoading) {
    return (
      <div className="py-16 text-center text-slate-400 text-xs">
        {t.loading}
      </div>
    );
  }

  if (!invoice) {
    return (
      <div className="py-16 text-center text-slate-400 text-xs">
        {t.noMatchingInvoices}
      </div>
    );
  }

  if (isDone) {
    return (
      <div className="py-10">
        <InvoiceSuccessState
          amount={invoice.grand_total || 0}
          vendorName={invoice.vendor_name || t.vendorUnnamed}
          invoiceDate={invoice.invoice_date}
          currency={invoice.currency}
          calculationStatus={invoice.calculation_status}
          reviewStatus={invoice.review_status}
          onUploadAnother={() => navigate('/upload')}
        />
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {/* Back button */}
      <div className="max-w-2xl mx-auto flex items-center justify-between">
        <Link
          to="/invoices"
          className="inline-flex items-center gap-1.5 text-xs text-slate-500 hover:text-slate-800 font-semibold py-1 px-2 rounded-lg hover:bg-slate-100 transition"
        >
          <ArrowLeft className="w-4 h-4" />
          <span>{t.navInvoices}</span>
        </Link>
      </div>

      <InvoiceSummaryCard
        invoice={invoice}
        onConfirmVerified={handleConfirmVerified}
        onSaveDraft={handleSaveDraft}
        onDelete={handleDelete}
      />
    </div>
  );
};
