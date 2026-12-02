import { formatMoney } from '../utils/currency';
import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { useLanguage } from '../context/LanguageContext';
import { Search, Plus, Trash2, ArrowRight, AlertTriangle, FileText, ArrowUpDown } from 'lucide-react';
import { Invoice } from '../types';
import { CalculationBadge, ReviewBadge, DemoBadge } from '../components/common/Badge';
import { DeleteConfirmationModal } from '../components/common/DeleteConfirmationModal';
import { invoiceApi } from '../services/api';

export const InvoicesListPage: React.FC = () => {
  const { t } = useLanguage();
  const [invoices, setInvoices] = useState<Invoice[]>([]);
  const [searchQuery, setSearchQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [sortBy, setSortBy] = useState('date_desc');
  const [includeDemo, setIncludeDemo] = useState(true);
  const [isLoading, setIsLoading] = useState(true);

  // Delete modal state
  const [invoiceToDelete, setInvoiceToDelete] = useState<string | null>(null);
  const [isDeleting, setIsDeleting] = useState(false);

  useEffect(() => {
    loadInvoices();
  }, [includeDemo, statusFilter, sortBy]);

  const loadInvoices = async () => {
    setIsLoading(true);
    try {
      const data = await invoiceApi.list({
        search: searchQuery || undefined,
        status: statusFilter,
        sort_by: sortBy,
        include_demo: includeDemo,
      });
      setInvoices(data || []);
    } catch (err) {
      console.warn('Failed to fetch invoices:', err);
      setInvoices([]);
    } finally {
      setIsLoading(false);
    }
  };

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    loadInvoices();
  };

  const handleConfirmDelete = async () => {
    if (!invoiceToDelete) return;
    setIsDeleting(true);
    try {
      await invoiceApi.delete(invoiceToDelete);
      setInvoices((prev) => prev.filter((inv) => inv.id !== invoiceToDelete));
      setInvoiceToDelete(null);
      await loadInvoices();
    } catch (err) {
      console.error('Delete failed:', err);
    } finally {
      setIsDeleting(false);
    }
  };

  // Client-side sort fallback
  const sortedInvoices = [...invoices].sort((a, b) => {
    if (sortBy === 'date_asc') {
      return (a.invoice_date || '').localeCompare(b.invoice_date || '');
    } else if (sortBy === 'total_desc') {
      return (b.grand_total || 0) - (a.grand_total || 0);
    } else if (sortBy === 'total_asc') {
      return (a.grand_total || 0) - (b.grand_total || 0);
    } else if (sortBy === 'vendor_asc') {
      return (a.vendor_name || '').localeCompare(b.vendor_name || '');
    }
    // Default date_desc
    return (b.created_at || '').localeCompare(a.created_at || '');
  });

  const filteredInvoices = sortedInvoices.filter((inv) => {
    if (!includeDemo && inv.is_demo) return false;
    const query = searchQuery.toLowerCase();
    if (!query) return true;
    return (
      inv.invoice_number?.toLowerCase().includes(query) ||
      inv.vendor_name?.toLowerCase().includes(query) ||
      inv.vendor_gstin?.toLowerCase().includes(query)
    );
  });

  return (
    <div className="space-y-6 max-w-5xl mx-auto">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 tracking-tight">{t.invoicesTitle}</h1>
          <p className="text-xs sm:text-sm text-slate-500 mt-0.5">
            {t.invoicesSubtitle}
          </p>
        </div>
        <Link
          to="/upload"
          className="inline-flex items-center gap-2 px-4 py-2 bg-ink hover:bg-stone-700 text-white font-semibold text-xs rounded-full shadow-pop transition w-fit"
        >
          <Plus className="w-4 h-4" />
          <span>{t.navScanInvoice}</span>
        </Link>
      </div>

      {/* Filter, Search, and Sort Bar */}
      <div className="bg-white p-3.5 sm:p-4 rounded-3xl border-2 border-ink shadow-pop flex flex-col md:flex-row items-center justify-between gap-3">
        <form onSubmit={handleSearchSubmit} className="relative w-full md:w-80">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            placeholder={t.searchPlaceholder}
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="w-full pl-9 pr-3 py-2 border border-slate-200 rounded-xl text-xs focus:ring-1 focus:ring-emerald-500 focus:outline-none"
          />
        </form>

        <div className="flex flex-wrap items-center gap-2.5 w-full md:w-auto justify-between md:justify-end text-xs">
          {/* Status Filter */}
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="px-3 py-2 border border-slate-200 rounded-xl text-xs font-semibold text-slate-700 focus:outline-none bg-white"
          >
            <option value="ALL">{t.allStatuses}</option>
            <option value="CONSISTENT">{t.mathConsistent}</option>
            <option value="DISCREPANCY">{t.mathDiscrepancy}</option>
            <option value="INCOMPLETE">{t.badgeIncomplete}</option>
            <option value="PENDING">{t.pendingReview}</option>
            <option value="VERIFIED">{t.verified}</option>
          </select>

          {/* Sort By */}
          <select
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value)}
            className="px-3 py-2 border border-slate-200 rounded-xl text-xs font-semibold text-slate-700 focus:outline-none bg-white"
          >
            <option value="date_desc">{t.sortByDateDesc}</option>
            <option value="date_asc">{t.sortByDateAsc}</option>
            <option value="total_desc">{t.sortByTotalDesc}</option>
            <option value="total_asc">{t.sortByTotalAsc}</option>
            <option value="vendor_asc">{t.sortByVendorAsc}</option>
          </select>

          {/* Show Demo Toggle */}
          <label className="flex items-center gap-2 text-xs font-semibold text-slate-600 cursor-pointer bg-slate-50 px-2.5 py-1.5 rounded-xl border border-slate-200/80">
            <input
              type="checkbox"
              checked={includeDemo}
              onChange={(e) => setIncludeDemo(e.target.checked)}
              className="rounded text-emerald-600 focus:ring-emerald-500"
            />
            <span>{t.showDemo}</span>
          </label>
        </div>
      </div>

      {/* Invoices List */}
      <div className="bg-white rounded-3xl border-2 border-ink shadow-pop overflow-hidden">
        {isLoading ? (
          <div className="py-16 text-center text-slate-400 text-xs">
            {t.loading}
          </div>
        ) : filteredInvoices.length > 0 ? (
          <div className="divide-y divide-slate-100">
            {filteredInvoices.map((inv) => (
              <div
                key={inv.id}
                className="p-4 sm:px-5 hover:bg-slate-50/70 transition flex items-center justify-between gap-3"
              >
                <div className="flex items-center gap-3 min-w-0">
                  <div className="w-10 h-10 rounded-xl bg-slate-100 text-slate-800 font-bold flex items-center justify-center flex-shrink-0 text-xs">
                    {inv.vendor_name ? inv.vendor_name.charAt(0).toUpperCase() : 'I'}
                  </div>

                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="font-bold text-slate-900 text-xs sm:text-sm truncate">
                        {inv.vendor_name || t.vendorUnnamed}
                      </span>
                      {inv.is_demo && <DemoBadge />}
                      {inv.is_duplicate && (
                        <span
                          className="px-2 py-0.5 bg-amber-50 text-amber-800 border border-amber-200 rounded-full text-[10px] font-bold flex items-center gap-1"
                          title={inv.duplicate_reason || 'Duplicate detected'}
                        >
                          <AlertTriangle className="w-3 h-3 text-amber-600" />
                          <span>Duplicate</span>
                        </span>
                      )}
                    </div>
                    <div className="text-[11px] text-slate-400 mt-0.5">
                      {inv.invoice_date || t.notSpecified} · {inv.invoice_number || t.notDetected}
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

                  <div className="flex items-center gap-1">
                    <Link
                      to={`/invoices/${inv.id}/verify`}
                      className="p-2 text-slate-400 hover:text-emerald-700 rounded-lg hover:bg-slate-100 transition"
                      title="Review invoice"
                    >
                      <ArrowRight className="w-4 h-4" />
                    </Link>

                    <button
                      type="button"
                      onClick={() => setInvoiceToDelete(inv.id)}
                      className="p-2 text-slate-400 hover:text-rose-600 rounded-lg hover:bg-rose-50 transition"
                      title="Delete invoice"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                </div>
              </div>
            ))}
          </div>
        ) : (
          <div className="py-16 text-center space-y-3 px-4">
            <div className="w-12 h-12 bg-slate-100 text-slate-400 rounded-2xl flex items-center justify-center mx-auto">
              <FileText className="w-6 h-6" />
            </div>
            <div>
              <h4 className="text-sm font-bold text-slate-800">{t.noMatchingInvoices}</h4>
              <p className="text-xs text-slate-400 mt-1 max-w-sm mx-auto">
                {t.emptyAccountDesc}
              </p>
            </div>
            <Link
              to="/upload"
              className="inline-flex items-center gap-2 px-4 py-2 bg-ink hover:bg-stone-700 text-white font-semibold text-xs rounded-full shadow-pop transition"
            >
              <Plus className="w-4 h-4" />
              <span>{t.navScanInvoice}</span>
            </Link>
          </div>
        )}
      </div>

      {/* Accessible Delete Confirmation Modal */}
      <DeleteConfirmationModal
        isOpen={invoiceToDelete !== null}
        title={t.deleteModalTitle}
        message={t.deleteModalDesc}
        confirmText={t.deleteConfirmButton}
        cancelText={t.deleteCancelButton}
        isLoading={isDeleting}
        onConfirm={handleConfirmDelete}
        onCancel={() => setInvoiceToDelete(null)}
      />
    </div>
  );
};
