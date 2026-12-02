import { currencyPrefix } from '../../utils/currency';
import React, { useEffect, useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Link } from 'react-router-dom';
import { useLanguage } from '../../context/LanguageContext';
import {
  CheckCircle2,
  AlertTriangle,
  ChevronDown,
  ChevronUp,
  FileText,
  Calendar,
  Hash,
  ShoppingBag,
  ShieldCheck,
  Edit3,
  Eye,
  Trash2,
  RotateCw,
  History,
  AlertCircle,
} from 'lucide-react';
import { Invoice, InvoiceLineItem } from '../../types';
import { LineItemsEditor } from './LineItemsEditor';
import { DocumentViewer } from './DocumentViewer';
import { DeleteConfirmationModal } from '../common/DeleteConfirmationModal';
import { CalculationBadge, ReviewBadge } from '../common/Badge';
import { invoiceApi } from '../../services/api';

interface InvoiceSummaryCardProps {
  invoice: Invoice;
  onConfirmVerified: (updated: Invoice) => Promise<void> | void;
  onSaveDraft?: (updated: Invoice) => Promise<void> | void;
  onDelete?: () => Promise<void> | void;
}

export function buildInvoiceUpdatePayload(inv: Invoice): Partial<Invoice> {
  return {
    invoice_number: inv.invoice_number || undefined,
    invoice_date: inv.invoice_date || undefined,
    due_date: inv.due_date || undefined,
    invoice_type: inv.invoice_type || 'TAX_INVOICE',
    currency: inv.currency || 'INR',
    vendor_name: inv.vendor_name || undefined,
    vendor_address: inv.vendor_address || undefined,
    vendor_gstin: inv.vendor_gstin || undefined,
    vendor_phone: inv.vendor_phone || undefined,
    vendor_email: inv.vendor_email || undefined,
    customer_name: inv.customer_name || undefined,
    customer_address: inv.customer_address || undefined,
    customer_gstin: inv.customer_gstin || undefined,
    subtotal: Number(inv.subtotal || 0),
    discount_amount: Number(inv.discount_amount || 0),
    taxable_amount: Number(inv.taxable_amount ?? Math.max(0, Number(inv.subtotal || 0) - Number(inv.discount_amount || 0))),
    cgst_amount: Number(inv.cgst_amount || 0),
    sgst_amount: Number(inv.sgst_amount || 0),
    igst_amount: Number(inv.igst_amount || 0),
    other_charges: Number(inv.other_charges || 0),
    round_off: Number(inv.round_off || 0),
    grand_total: Number(inv.grand_total || 0),
    line_items: (inv.line_items || []).map((it) => ({
      item_name: it.item_name || 'Item',
      hsn_code: it.hsn_code || undefined,
      quantity: Number(it.quantity ?? 1),
      unit_price: Number(it.unit_price ?? 0),
      discount: Number(it.discount ?? 0),
      tax_rate: Number(it.tax_rate ?? 18),
      tax_amount: Number(it.tax_amount ?? 0),
      line_total: Number(it.line_total ?? 0),
      confidence: Number(it.confidence ?? 1.0),
    })),
  };
}

function toIsoDateValue(raw?: string): string {
  if (!raw) return '';
  const trimmed = raw.trim();
  if (/^\d{4}-\d{2}-\d{2}$/.test(trimmed)) return trimmed;
  const m = trimmed.match(/^(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{2,4})$/);
  if (m) {
    const day = m[1].padStart(2, '0');
    const month = m[2].padStart(2, '0');
    const year = m[3].length === 2 ? `20${m[3]}` : m[3];
    return `${year}-${month}-${day}`;
  }
  return '';
}

export const InvoiceSummaryCard: React.FC<InvoiceSummaryCardProps> = ({
  invoice,
  onConfirmVerified,
  onSaveDraft,
  onDelete,
}) => {
  const { t } = useLanguage();
  const [data, setData] = useState<Invoice>(invoice);

  const [showLineItems, setShowLineItems] = useState(true);
  const [showTaxBreakdown, setShowTaxBreakdown] = useState(false);
  const [showEditForm, setShowEditForm] = useState(false);
  const [showDocument, setShowDocument] = useState(false);
  const [showCorrectionHistory, setShowCorrectionHistory] = useState(false);
  const [showDeleteModal, setShowDeleteModal] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);

  const [isRechecking, setIsRechecking] = useState(false);
  const [recheckMessage, setRecheckMessage] = useState<{
    type: 'success' | 'warning';
    text: string;
    suggestion?: { field: keyof Invoice; value: number; label: string };
  } | null>(null);

  useEffect(() => {
    setData(invoice);
  }, [invoice]);

  const hasDiscrepancy = data.calculation_status === 'MATH_DISCREPANCY';
  const isIncomplete = data.calculation_status === 'INCOMPLETE_DATA';
  const isHumanVerified = data.review_status === 'HUMAN_CONFIRMED';

  const currencySymbol = currencyPrefix(data.currency);
  const itemsCount = data.line_items ? data.line_items.length : 0;

  const discrepancyIssue = data.validation_issues?.find(
    (i) => i.issue_type === 'CALCULATION_MISMATCH' || i.issue_type === 'GST_INCONSISTENCY'
  );

  const recomputeDependentTotals = (next: Invoice, updatedField?: keyof Invoice): Invoice => {
    const subtotal =
      updatedField === 'subtotal'
        ? Number(next.subtotal || 0)
        : next.line_items && next.line_items.length > 0 && updatedField === 'line_items'
        ? Number(next.line_items.reduce((acc, it) => acc + Number(it.line_total || 0), 0).toFixed(2))
        : Number(next.subtotal || 0);

    const discount = Number(next.discount_amount || 0);
    const taxable =
      updatedField === 'taxable_amount'
        ? Number(next.taxable_amount || 0)
        : Math.max(0, Number((subtotal - discount).toFixed(2)));

    const cgst = Number(next.cgst_amount || 0);
    const sgst = Number(next.sgst_amount || 0);
    const igst = Number(next.igst_amount || 0);
    const other = Number(next.other_charges || 0);
    const roundOff = Number(next.round_off || 0);

    const shouldAutoGrandTotal =
      updatedField === 'line_items' ||
      updatedField === 'subtotal' ||
      updatedField === 'discount_amount' ||
      updatedField === 'taxable_amount' ||
      updatedField === 'cgst_amount' ||
      updatedField === 'sgst_amount' ||
      updatedField === 'igst_amount' ||
      updatedField === 'other_charges' ||
      updatedField === 'round_off';

    const grandTotal = shouldAutoGrandTotal
      ? Number((taxable + cgst + sgst + igst + other + roundOff).toFixed(2))
      : Number(next.grand_total || 0);

    return {
      ...next,
      subtotal,
      taxable_amount: taxable,
      grand_total: grandTotal,
    };
  };

  const handleUpdateField = (field: keyof Invoice, val: any) => {
    setSaveError(null);
    setData((prev) => {
      const updated = { ...prev, [field]: val, has_user_corrections: true };
      return recomputeDependentTotals(updated, field);
    });
  };

  const handleLineItemsChange = (items: InvoiceLineItem[]) => {
    setSaveError(null);
    setData((prev) => {
      const updated = { ...prev, line_items: items, has_user_corrections: true };
      return recomputeDependentTotals(updated, 'line_items');
    });
  };

  // Recalculate live against current form values (including unsaved edits)
  const handleRecalculate = async () => {
    setIsRechecking(true);
    setRecheckMessage(null);

    try {
      const res = await invoiceApi.recalculatePreview({
        subtotal: Number(data.subtotal || 0),
        discount_amount: Number(data.discount_amount || 0),
        taxable_amount: Number(data.taxable_amount || 0),
        cgst_amount: Number(data.cgst_amount || 0),
        sgst_amount: Number(data.sgst_amount || 0),
        igst_amount: Number(data.igst_amount || 0),
        other_charges: Number(data.other_charges || 0),
        round_off: Number(data.round_off || 0),
        grand_total: Number(data.grand_total || 0),
        line_items: data.line_items || [],
      });

      setData((prev) => ({
        ...prev,
        calculation_status: res.calculation_status,
        validation_issues: res.issues,
      }));

      if (res.has_discrepancy) {
        const topSug = res.suggestions?.[0];
        setRecheckMessage({
          type: 'warning',
          text: t.recalculateDiscrepancy,
          suggestion: topSug
            ? {
                field: topSug.field_name,
                value: topSug.suggested_value,
                label: topSug.formatted_value,
              }
            : undefined,
        });
      } else {
        setRecheckMessage({
          type: 'success',
          text: t.recalculateSuccess,
        });
      }
    } catch (err) {
      console.warn('Backend recalculate preview error, using local fallback:', err);
      const itemsSum = (data.line_items || []).reduce((acc, it) => acc + Number(it.line_total || 0), 0);
      const subtotal = data.subtotal ?? itemsSum;
      const discount = data.discount_amount || 0;
      const taxable = Math.max(0, subtotal - discount);
      const cgst = data.cgst_amount || 0;
      const sgst = data.sgst_amount || 0;
      const igst = data.igst_amount || 0;
      const other = data.other_charges || 0;
      const roundOff = data.round_off || 0;
      const expectedGrandTotal = taxable + cgst + sgst + igst + other + roundOff;
      const currentGrandTotal = data.grand_total || 0;

      const foundDiscrepancy = Math.abs(expectedGrandTotal - currentGrandTotal) > 0.5;
      setData((prev) => ({
        ...prev,
        calculation_status: foundDiscrepancy ? 'MATH_DISCREPANCY' : 'MATH_CONSISTENT',
      }));
      setRecheckMessage(
        foundDiscrepancy
          ? {
              type: 'warning',
              text: t.recalculateDiscrepancy,
              suggestion: {
                field: 'grand_total',
                value: Number(expectedGrandTotal.toFixed(2)),
                label: `${currencySymbol}${expectedGrandTotal.toFixed(2)}`,
              },
            }
          : { type: 'success', text: t.recalculateSuccess }
      );
    } finally {
      setIsRechecking(false);
    }
  };

  const handleApplySuggestion = (field: keyof Invoice, value: any) => {
    handleUpdateField(field, value);
    setRecheckMessage(null);
  };

  const handleSaveDraftClick = async () => {
    if (!onSaveDraft) return;
    setIsSaving(true);
    setSaveError(null);
    try {
      await onSaveDraft(data);
    } catch (err: any) {
      setSaveError(err?.response?.data?.detail || 'Failed to save invoice edits. Please try again.');
    } finally {
      setIsSaving(false);
    }
  };

  const handleConfirm = async () => {
    setIsSaving(true);
    setSaveError(null);
    try {
      await onConfirmVerified(data);
    } catch (err: any) {
      setSaveError(err?.response?.data?.detail || 'Failed to save and confirm invoice. Please try again.');
    } finally {
      setIsSaving(false);
    }
  };

  const handleConfirmDelete = async () => {
    if (!onDelete) return;
    setIsDeleting(true);
    setSaveError(null);
    try {
      await onDelete();
      setShowDeleteModal(false);
    } catch (err: any) {
      setSaveError(err?.response?.data?.detail || 'Failed to delete invoice. Please try again.');
      setShowDeleteModal(false);
    } finally {
      setIsDeleting(false);
    }
  };

  return (
    <div className="max-w-2xl mx-auto w-full space-y-4">
      {saveError && (
        <div className="p-3.5 bg-rose-50 border border-rose-200 rounded-xl text-xs text-rose-800 flex items-center gap-2">
          <AlertCircle className="w-4 h-4 text-rose-600 flex-shrink-0" />
          <span>{saveError}</span>
        </div>
      )}

      {/* Duplicate Warning Alert */}
      {data.is_duplicate && (
        <div className="p-4 bg-amber-50 border border-amber-200 rounded-2xl text-xs text-amber-900 flex items-start gap-3 shadow-xs">
          <AlertTriangle className="w-5 h-5 text-amber-600 flex-shrink-0 mt-0.5" />
          <div className="space-y-1 flex-1">
            <div className="font-bold text-amber-950 flex items-center justify-between">
              <span>{t.duplicateWarningTitle}</span>
              <span className="text-[10px] uppercase font-bold bg-amber-100 text-amber-800 px-2 py-0.5 rounded-full border border-amber-300">
                Warning
              </span>
            </div>
            <p className="text-amber-800 text-[11px] leading-relaxed">
              {data.duplicate_reason ||
                'This document has conflicting matching signals with an existing invoice in your records.'}
            </p>
            {data.duplicate_of_id && (
              <div className="pt-1">
                <Link
                  to={`/invoices/${data.duplicate_of_id}/verify`}
                  className="font-bold text-amber-900 hover:text-amber-950 underline text-[11px] inline-flex items-center gap-1"
                >
                  <span>{t.viewConflictingInvoice}</span>
                  <span>→</span>
                </Link>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Recheck Feedback Alert */}
      <AnimatePresence>
        {recheckMessage && (
          <motion.div
            initial={{ opacity: 0, y: -8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -8 }}
            className={`p-3.5 rounded-xl border text-xs flex flex-col sm:flex-row sm:items-center justify-between gap-2 shadow-xs ${
              recheckMessage.type === 'success'
                ? 'bg-emerald-50 border-emerald-200 text-emerald-900'
                : 'bg-amber-50 border-amber-200 text-amber-900'
            }`}
          >
            <div className="flex items-center gap-2">
              {recheckMessage.type === 'success' ? (
                <CheckCircle2 className="w-4 h-4 text-emerald-600 flex-shrink-0" />
              ) : (
                <AlertTriangle className="w-4 h-4 text-amber-600 flex-shrink-0" />
              )}
              <span className="font-semibold">{recheckMessage.text}</span>
            </div>

            {recheckMessage.suggestion && (
              <div className="flex items-center gap-2 pt-1 sm:pt-0">
                <span className="text-[11px] text-amber-800">
                  {t.suggestedFix}{' '}
                  <span className="font-mono font-bold">{recheckMessage.suggestion.label}</span>
                </span>
                <button
                  type="button"
                  onClick={() =>
                    handleApplySuggestion(
                      recheckMessage.suggestion!.field,
                      recheckMessage.suggestion!.value
                    )
                  }
                  className="px-2.5 py-1 bg-amber-600 hover:bg-amber-700 text-white font-semibold rounded-lg text-[11px] transition"
                >
                  {t.applySuggestion}
                </button>
              </div>
            )}
          </motion.div>
        )}
      </AnimatePresence>

      {/* Main Review Card */}
      <div className="bg-white rounded-3xl border-2 border-ink shadow-pop-lg overflow-hidden transition">
        {/* Top Header Badges (independent Math + Human Review status) */}
        <div className="px-5 py-3.5 border-b border-slate-100 flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2">
            <CalculationBadge status={data.calculation_status} />
            <ReviewBadge status={data.review_status} />
            <span className="text-[11px] text-slate-400 font-medium hidden sm:inline">
              {isHumanVerified ? t.confirmedAndSaved : t.readyToReview}
            </span>
          </div>

          <button
            type="button"
            onClick={() => setShowDocument(!showDocument)}
            className="inline-flex items-center gap-1.5 text-xs text-slate-600 hover:text-slate-900 font-semibold py-1 px-2.5 rounded-lg hover:bg-slate-100 transition"
          >
            <Eye className="w-3.5 h-3.5 text-emerald-600" />
            <span>{showDocument ? t.hideOriginal : t.viewOriginal}</span>
          </button>
        </div>

        {/* Collapsible Document Preview */}
        <AnimatePresence>
          {showDocument && (
            <motion.div
              initial={{ height: 0, opacity: 0 }}
              animate={{ height: 'auto', opacity: 1 }}
              exit={{ height: 0, opacity: 0 }}
              className="overflow-hidden border-b border-slate-200 bg-slate-900 p-3"
            >
              <div className="h-80 sm:h-96">
                <DocumentViewer
                  invoiceId={data.id}
                  fileUrl={data.file_url}
                  originalFilename={data.original_filename}
                  mimeType={data.mime_type}
                />
              </div>
            </motion.div>
          )}
        </AnimatePresence>

        {/* Hero Invoice Summary */}
        <div className="p-6 sm:p-8 space-y-6">
          <div className="flex flex-col sm:flex-row sm:items-baseline sm:justify-between gap-2">
            <div>
              <div className="text-xs text-slate-400 font-semibold uppercase tracking-wider">
                {t.totalInvoicedAmount}
              </div>
              <div className="text-3xl sm:text-4xl font-extrabold text-slate-900 tracking-tight font-mono mt-1">
                {currencySymbol}
                {(data.grand_total || 0).toLocaleString('en-IN', {
                  minimumFractionDigits: 2,
                })}
              </div>
            </div>

            <div className="sm:text-right">
              <div className="text-base sm:text-lg font-bold text-slate-800">
                {data.vendor_name || t.vendorUnnamed}
              </div>
              {data.vendor_gstin && (
                <div className="text-xs font-mono text-slate-400">GSTIN: {data.vendor_gstin}</div>
              )}
            </div>
          </div>

          {/* Key Facts Pill Grid */}
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-2.5 pt-1">
            <div className="bg-slate-50 p-3 rounded-xl border border-slate-100 flex items-center gap-2.5">
              <Hash className="w-4 h-4 text-emerald-600 flex-shrink-0" />
              <div className="min-w-0">
                <div className="text-[10px] text-slate-400 font-semibold uppercase">
                  {t.invoiceNumber}
                </div>
                <div className="text-xs font-bold text-slate-800 truncate font-mono">
                  {data.invoice_number || t.notDetected}
                </div>
              </div>
            </div>

            <div className="bg-slate-50 p-3 rounded-xl border border-slate-100 flex items-center gap-2.5">
              <Calendar className="w-4 h-4 text-emerald-600 flex-shrink-0" />
              <div className="min-w-0">
                <div className="text-[10px] text-slate-400 font-semibold uppercase">{t.date}</div>
                <div className="text-xs font-bold text-slate-800 truncate">
                  {data.invoice_date || t.notSpecified}
                </div>
              </div>
            </div>

            <div className="bg-slate-50 p-3 rounded-xl border border-slate-100 flex items-center gap-2.5 col-span-2 sm:col-span-1">
              <ShoppingBag className="w-4 h-4 text-emerald-600 flex-shrink-0" />
              <div className="min-w-0">
                <div className="text-[10px] text-slate-400 font-semibold uppercase">{t.items}</div>
                <div className="text-xs font-bold text-slate-800 truncate">
                  {itemsCount} {itemsCount === 1 ? t.itemDetected : t.itemsDetected}
                </div>
              </div>
            </div>
          </div>

          {/* Calculation Verification Feedback Card */}
          {hasDiscrepancy ? (
            <div className="p-4 bg-amber-50/80 border border-amber-200 rounded-xl space-y-2">
              <div className="flex items-start gap-2.5">
                <AlertTriangle className="w-5 h-5 text-amber-600 flex-shrink-0 mt-0.5" />
                <div>
                  <h4 className="text-sm font-bold text-amber-900">{t.somethingDoesntAddUp}</h4>
                  <p className="text-xs text-amber-800 mt-0.5 leading-relaxed">
                    {discrepancyIssue?.message ||
                      'The item totals or taxes do not match the final amount on this invoice.'}
                  </p>
                </div>
              </div>

              <div className="pt-2 flex justify-end">
                <button
                  type="button"
                  onClick={() => setShowEditForm(true)}
                  className="text-xs font-bold text-amber-900 hover:text-amber-950 underline flex items-center gap-1"
                >
                  <Edit3 className="w-3.5 h-3.5" /> {t.reviewDiscrepancyAndCorrect}
                </button>
              </div>
            </div>
          ) : isIncomplete ? (
            <div className="p-4 bg-slate-100 border border-slate-200 rounded-xl flex items-start gap-2.5">
              <AlertTriangle className="w-5 h-5 text-slate-500 flex-shrink-0 mt-0.5" />
              <div>
                <h4 className="text-sm font-semibold text-slate-800">{t.missingInfoDetected}</h4>
                <p className="text-xs text-slate-500 mt-0.5">{t.missingInfoDesc}</p>
              </div>
            </div>
          ) : (
            <div className="p-4 bg-emerald-50/70 border border-emerald-200 rounded-xl flex items-start gap-3">
              <CheckCircle2 className="w-5 h-5 text-emerald-600 flex-shrink-0 mt-0.5" />
              <div>
                <h4 className="text-sm font-bold text-emerald-900">{t.calcLookCorrect}</h4>
                <p className="text-xs text-emerald-800/90 mt-0.5 leading-relaxed">
                  {t.calcLookCorrectDesc}
                </p>
              </div>
            </div>
          )}

          {/* Progressive Disclosure Sections */}
          <div className="pt-2 border-t border-slate-100 space-y-2.5 text-xs">
            {/* 1. Line Items Accordion */}
            <div className="border border-slate-200/80 rounded-xl overflow-hidden shadow-xs">
              <button
                type="button"
                onClick={() => setShowLineItems(!showLineItems)}
                className="w-full px-4 py-3 bg-slate-50/80 hover:bg-slate-100/80 flex items-center justify-between text-slate-800 font-bold transition"
              >
                <span className="flex items-center gap-2">
                  <ShoppingBag className="w-4 h-4 text-emerald-600" />
                  {t.viewLineItems} ({itemsCount})
                </span>
                {showLineItems ? (
                  <ChevronUp className="w-4 h-4 text-slate-500" />
                ) : (
                  <ChevronDown className="w-4 h-4 text-slate-500" />
                )}
              </button>

              <AnimatePresence initial={false}>
                {showLineItems && (
                  <motion.div
                    initial={{ height: 0, opacity: 0 }}
                    animate={{ height: 'auto', opacity: 1 }}
                    exit={{ height: 0, opacity: 0 }}
                    className="p-4 bg-white border-t border-slate-100 space-y-2.5"
                  >
                    <div className="divide-y divide-slate-100">
                      {data.line_items?.map((item, idx) => (
                        <div key={idx} className="py-2.5 flex items-center justify-between gap-3">
                          <div className="min-w-0 flex-1">
                            <div className="font-semibold text-slate-800 truncate">
                              {item.item_name}
                            </div>
                            <div className="text-[11px] text-slate-400 mt-0.5">
                              {item.quantity} × {currencySymbol}
                              {Number(item.unit_price || 0).toFixed(2)}
                              {item.discount ? ` (${t.discount}: ${currencySymbol}${item.discount})` : ''}
                            </div>
                          </div>
                          <div className="font-bold text-slate-900 font-mono text-right flex-shrink-0">
                            {currencySymbol}
                            {Number(item.line_total || 0).toFixed(2)}
                          </div>
                        </div>
                      ))}
                      {itemsCount === 0 && (
                        <div className="py-4 text-center text-slate-400 text-xs">
                          {t.noItemsDetected}
                        </div>
                      )}
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>

            {/* 2. Tax Breakdown Accordion */}
            <div className="border border-slate-200/80 rounded-xl overflow-hidden">
              <button
                type="button"
                onClick={() => setShowTaxBreakdown(!showTaxBreakdown)}
                className="w-full px-4 py-3 bg-slate-50/60 hover:bg-slate-100/60 flex items-center justify-between text-slate-700 font-semibold transition"
              >
                <span className="flex items-center gap-2">
                  <FileText className="w-4 h-4 text-slate-500" />
                  {t.viewTaxBreakdown}
                </span>
                {showTaxBreakdown ? (
                  <ChevronUp className="w-4 h-4 text-slate-400" />
                ) : (
                  <ChevronDown className="w-4 h-4 text-slate-400" />
                )}
              </button>

              <AnimatePresence>
                {showTaxBreakdown && (
                  <motion.div
                    initial={{ height: 0, opacity: 0 }}
                    animate={{ height: 'auto', opacity: 1 }}
                    exit={{ height: 0, opacity: 0 }}
                    className="p-4 bg-white border-t border-slate-100 space-y-2 text-slate-600 font-mono text-xs"
                  >
                    <div className="flex justify-between py-1">
                      <span className="font-sans text-slate-500">{t.subtotal}:</span>
                      <span>
                        {currencySymbol}
                        {(data.subtotal || 0).toFixed(2)}
                      </span>
                    </div>
                    {data.discount_amount ? (
                      <div className="flex justify-between py-1 text-slate-500">
                        <span className="font-sans">{t.discount}:</span>
                        <span>
                          -{currencySymbol}
                          {data.discount_amount.toFixed(2)}
                        </span>
                      </div>
                    ) : null}
                    <div className="flex justify-between py-1">
                      <span className="font-sans text-slate-500">{t.cgst}:</span>
                      <span>
                        {currencySymbol}
                        {(data.cgst_amount || 0).toFixed(2)}
                      </span>
                    </div>
                    <div className="flex justify-between py-1">
                      <span className="font-sans text-slate-500">{t.sgst}:</span>
                      <span>
                        {currencySymbol}
                        {(data.sgst_amount || 0).toFixed(2)}
                      </span>
                    </div>
                    <div className="flex justify-between py-1">
                      <span className="font-sans text-slate-500">{t.igst}:</span>
                      <span>
                        {currencySymbol}
                        {(data.igst_amount || 0).toFixed(2)}
                      </span>
                    </div>
                    {data.round_off ? (
                      <div className="flex justify-between py-1 text-slate-400">
                        <span className="font-sans">{t.roundOff}:</span>
                        <span>
                          {currencySymbol}
                          {data.round_off.toFixed(2)}
                        </span>
                      </div>
                    ) : null}
                    <div className="flex justify-between py-2 border-t border-slate-100 font-bold text-slate-900 text-sm">
                      <span className="font-sans">{t.grandTotal}:</span>
                      <span>
                        {currencySymbol}
                        {(data.grand_total || 0).toFixed(2)}
                      </span>
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>

            {/* 3. Inline Edit Accordion */}
            <div className="border border-slate-200/80 rounded-xl overflow-hidden">
              <button
                type="button"
                onClick={() => setShowEditForm(!showEditForm)}
                className="w-full px-4 py-3 bg-slate-50/60 hover:bg-slate-100/60 flex items-center justify-between text-slate-700 font-semibold transition"
              >
                <span className="flex items-center gap-2">
                  <Edit3 className="w-4 h-4 text-slate-500" />
                  {t.editInvoiceInfo}
                </span>
                {showEditForm ? (
                  <ChevronUp className="w-4 h-4 text-slate-400" />
                ) : (
                  <ChevronDown className="w-4 h-4 text-slate-400" />
                )}
              </button>

              <AnimatePresence>
                {showEditForm && (
                  <motion.div
                    initial={{ height: 0, opacity: 0 }}
                    animate={{ height: 'auto', opacity: 1 }}
                    exit={{ height: 0, opacity: 0 }}
                    className="p-4 bg-white border-t border-slate-100 space-y-4"
                  >
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                      <div>
                        <label className="block text-slate-500 font-semibold mb-1">
                          {t.vendorNameLabel}
                        </label>
                        <input
                          type="text"
                          value={data.vendor_name || ''}
                          onChange={(e) => handleUpdateField('vendor_name', e.target.value)}
                          className="w-full px-3 py-1.5 border border-slate-200 rounded-lg text-xs"
                        />
                      </div>

                      <div>
                        <label className="block text-slate-500 font-semibold mb-1">
                          {t.invoiceNumberLabel}
                        </label>
                        <input
                          type="text"
                          value={data.invoice_number || ''}
                          onChange={(e) => handleUpdateField('invoice_number', e.target.value)}
                          className="w-full px-3 py-1.5 border border-slate-200 rounded-lg font-mono text-xs"
                        />
                      </div>

                      <div>
                        <label className="block text-slate-500 font-semibold mb-1">
                          {t.invoiceDateLabel}
                        </label>
                        <input
                          type="date"
                          value={toIsoDateValue(data.invoice_date)}
                          onChange={(e) => handleUpdateField('invoice_date', e.target.value)}
                          className="w-full px-3 py-1.5 border border-slate-200 rounded-lg text-xs"
                        />
                      </div>

                      <div>
                        <label className="block text-slate-500 font-semibold mb-1">
                          {t.subtotal} ({currencySymbol})
                        </label>
                        <input
                          type="number"
                          step="0.01"
                          value={data.subtotal ?? 0}
                          onChange={(e) =>
                            handleUpdateField('subtotal', parseFloat(e.target.value) || 0)
                          }
                          className="w-full px-3 py-1.5 border border-slate-200 rounded-lg font-mono text-xs"
                        />
                      </div>

                      <div>
                        <label className="block text-slate-500 font-semibold mb-1">
                          {t.cgst} ({currencySymbol})
                        </label>
                        <input
                          type="number"
                          step="0.01"
                          value={data.cgst_amount ?? 0}
                          onChange={(e) =>
                            handleUpdateField('cgst_amount', parseFloat(e.target.value) || 0)
                          }
                          className="w-full px-3 py-1.5 border border-slate-200 rounded-lg font-mono text-xs"
                        />
                      </div>

                      <div>
                        <label className="block text-slate-500 font-semibold mb-1">
                          {t.sgst} ({currencySymbol})
                        </label>
                        <input
                          type="number"
                          step="0.01"
                          value={data.sgst_amount ?? 0}
                          onChange={(e) =>
                            handleUpdateField('sgst_amount', parseFloat(e.target.value) || 0)
                          }
                          className="w-full px-3 py-1.5 border border-slate-200 rounded-lg font-mono text-xs"
                        />
                      </div>

                      <div>
                        <label className="block text-slate-500 font-semibold mb-1">
                          {t.igst} ({currencySymbol})
                        </label>
                        <input
                          type="number"
                          step="0.01"
                          value={data.igst_amount ?? 0}
                          onChange={(e) =>
                            handleUpdateField('igst_amount', parseFloat(e.target.value) || 0)
                          }
                          className="w-full px-3 py-1.5 border border-slate-200 rounded-lg font-mono text-xs"
                        />
                      </div>

                      <div>
                        <label className="block text-slate-500 font-semibold mb-1">
                          {t.totalAmountLabel} ({currencySymbol})
                        </label>
                        <input
                          type="number"
                          step="0.01"
                          value={data.grand_total ?? 0}
                          onChange={(e) =>
                            handleUpdateField('grand_total', parseFloat(e.target.value) || 0)
                          }
                          className="w-full px-3 py-1.5 border border-slate-200 rounded-lg font-mono text-xs font-bold"
                        />
                      </div>
                    </div>

                    <div className="pt-2">
                      <LineItemsEditor
                        items={data.line_items || []}
                        currency={data.currency}
                        onChange={handleLineItemsChange}
                      />
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>

            {/* 4. Correction History Accordion (when user edits exist) */}
            {data.correction_history && data.correction_history.length > 0 && (
              <div className="border border-slate-200/80 rounded-xl overflow-hidden">
                <button
                  type="button"
                  onClick={() => setShowCorrectionHistory(!showCorrectionHistory)}
                  className="w-full px-4 py-3 bg-slate-50/60 hover:bg-slate-100/60 flex items-center justify-between text-slate-700 font-semibold transition"
                >
                  <span className="flex items-center gap-2">
                    <History className="w-4 h-4 text-slate-500" />
                    Correction History ({data.correction_history.length})
                  </span>
                  {showCorrectionHistory ? (
                    <ChevronUp className="w-4 h-4 text-slate-400" />
                  ) : (
                    <ChevronDown className="w-4 h-4 text-slate-400" />
                  )}
                </button>

                <AnimatePresence>
                  {showCorrectionHistory && (
                    <motion.div
                      initial={{ height: 0, opacity: 0 }}
                      animate={{ height: 'auto', opacity: 1 }}
                      exit={{ height: 0, opacity: 0 }}
                      className="p-4 bg-white border-t border-slate-100 space-y-2 text-[11px]"
                    >
                      {data.correction_history.map((entry) => (
                        <div
                          key={entry.id}
                          className="flex items-center justify-between gap-2 py-1 border-b border-slate-100 last:border-0"
                        >
                          <span className="font-mono font-semibold text-slate-700">
                            {entry.field_name}
                          </span>
                          <span className="text-slate-500 truncate">
                            {entry.old_value ?? '—'} →{' '}
                            <span className="font-semibold text-slate-800">
                              {entry.new_value ?? '—'}
                            </span>
                          </span>
                        </div>
                      ))}
                    </motion.div>
                  )}
                </AnimatePresence>
              </div>
            )}
          </div>
        </div>

        {/* Footer Actions: Recalculate + Save as Draft + Confirm as Verified */}
        <div className="p-4 sm:p-5 bg-slate-50 border-t border-slate-200 flex flex-col sm:flex-row items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2 w-full sm:w-auto">
            {onDelete && (
              <button
                type="button"
                onClick={() => setShowDeleteModal(true)}
                className="p-2 text-slate-400 hover:text-rose-600 rounded-xl hover:bg-rose-50 transition"
                title={t.discard}
              >
                <Trash2 className="w-4 h-4" />
              </button>
            )}

            <button
              type="button"
              onClick={handleRecalculate}
              disabled={isRechecking || isSaving}
              className="px-3.5 py-2.5 bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-semibold rounded-xl flex items-center gap-1.5 transition"
              title="Re-run arithmetic checks"
            >
              <RotateCw
                className={`w-3.5 h-3.5 text-slate-600 ${isRechecking ? 'animate-spin' : ''}`}
              />
              <span>{isRechecking ? t.rechecking : t.recalculate}</span>
            </button>

            {onSaveDraft && (
              <button
                type="button"
                onClick={handleSaveDraftClick}
                disabled={isSaving}
                className="px-4 py-2.5 bg-white border border-slate-300 hover:bg-slate-100 text-slate-700 text-xs font-semibold rounded-xl transition disabled:opacity-50"
              >
                {t.saveAsDraft}
              </button>
            )}
          </div>

          <button
            type="button"
            onClick={handleConfirm}
            disabled={isSaving}
            className="w-full sm:w-auto px-7 py-2.5 bg-ink hover:bg-stone-700 text-white font-semibold text-xs rounded-full shadow-pop flex items-center justify-center gap-2 transition disabled:opacity-50"
          >
            <ShieldCheck className="w-4 h-4" />
            <span>{t.confirmAsVerified}</span>
          </button>
        </div>
      </div>

      {/* Accessible Delete Confirmation Modal */}
      {onDelete && (
        <DeleteConfirmationModal
          isOpen={showDeleteModal}
          title={t.deleteModalTitle}
          message={t.deleteModalDesc}
          confirmText={t.deleteConfirmButton}
          cancelText={t.deleteCancelButton}
          isLoading={isDeleting}
          onConfirm={handleConfirmDelete}
          onCancel={() => setShowDeleteModal(false)}
        />
      )}
    </div>
  );
};
