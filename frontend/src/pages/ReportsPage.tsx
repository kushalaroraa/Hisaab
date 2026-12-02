import React, { useState, useEffect } from 'react';
import { useLanguage } from '../context/LanguageContext';
import {
  Download,
  FileSpreadsheet,
  Building2,
  TrendingUp,
  Receipt,
  AlertTriangle,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  BarChart3,
} from 'lucide-react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
} from 'recharts';
import { reportsApi } from '../services/api';
import { ReportsSummary } from '../types';

export const ReportsPage: React.FC = () => {
  const { t } = useLanguage();
  const [reportType, setReportType] = useState('ALL_INVOICES');
  const [dateRange, setDateRange] = useState('all');
  const [includeDemo, setIncludeDemo] = useState(true);

  const [summary, setSummary] = useState<ReportsSummary | null>(null);
  const [taxData, setTaxData] = useState<any>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isExporting, setIsExporting] = useState<string | null>(null);
  const [downloadSuccess, setDownloadSuccess] = useState<string | null>(null);
  const [showTaxBreakdown, setShowTaxBreakdown] = useState(false);

  useEffect(() => {
    loadReportsData();
  }, [dateRange, includeDemo]);

  const loadReportsData = async () => {
    setIsLoading(true);
    try {
      const [sumData, taxRes] = await Promise.all([
        reportsApi.getSummary({ date_range: dateRange, include_demo: includeDemo }),
        reportsApi.getTaxSummary(includeDemo),
      ]);
      setSummary(sumData);
      setTaxData(taxRes);
    } catch (err) {
      console.warn('Failed to fetch reports summary:', err);
    } finally {
      setIsLoading(false);
    }
  };

  const handleExport = async (format: 'csv' | 'xlsx') => {
    setIsExporting(format);
    try {
      const blob = await reportsApi.export({
        format,
        report_type: reportType,
        date_range: dateRange,
        include_demo: includeDemo,
      });

      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `HISAB_${reportType}_${Date.now()}.${format}`;
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
      document.body.removeChild(a);

      setDownloadSuccess(`Exported report successfully as ${format.toUpperCase()}!`);
      setTimeout(() => setDownloadSuccess(null), 3500);
    } catch (err) {
      console.error('Export failed:', err);
    } finally {
      setIsExporting(null);
    }
  };

  const totalSpend = summary?.total_spend || 0;
  const totalInvoices = summary?.total_invoices || 0;
  const avgValue = summary?.avg_invoice_value || 0;
  const topVendors = summary?.top_vendors || [];
  const monthlySpending = summary?.monthly_spending || [];
  const statusDist = summary?.status_distribution || {
    consistent: 0,
    discrepancy: 0,
    incomplete: 0,
    pending_review: 0,
    verified: 0,
  };

  return (
    <div className="space-y-6 max-w-5xl mx-auto">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 tracking-tight">{t.reportsTitle}</h1>
          <p className="text-xs sm:text-sm text-slate-500 mt-0.5">
            {t.reportsSubtitle}
          </p>
        </div>

        {/* Demo Data Toggle */}
        <div className="flex items-center gap-2">
          <label className="flex items-center gap-2 text-xs font-semibold text-slate-600 bg-white px-3 py-1.5 rounded-xl border border-slate-200 cursor-pointer shadow-xs">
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

      {downloadSuccess && (
        <div className="p-3 bg-emerald-50 border border-emerald-200 rounded-xl text-xs font-semibold text-emerald-800 flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 text-emerald-600" />
          <span>{downloadSuccess}</span>
        </div>
      )}

      {/* Balanced Financial & Management Overview Cards */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 sm:gap-4">
        <div className="bg-white p-4 sm:p-5 rounded-3xl border-2 border-ink shadow-pop">
          <div className="text-[11px] font-bold text-slate-400 uppercase tracking-wider flex items-center gap-1.5">
            <TrendingUp className="w-3.5 h-3.5 text-emerald-600" />
            <span>{t.totalExpenses}</span>
          </div>
          <div className="text-xl sm:text-2xl font-extrabold text-slate-900 font-mono mt-1">
            ₹{totalSpend.toLocaleString('en-IN', { maximumFractionDigits: 0 })}
          </div>
          <div className="text-[11px] text-slate-400 mt-1">{t.recordedSpend}</div>
        </div>

        <div className="bg-white p-4 sm:p-5 rounded-3xl border-2 border-ink shadow-pop">
          <div className="text-[11px] font-bold text-slate-400 uppercase tracking-wider flex items-center gap-1.5">
            <Receipt className="w-3.5 h-3.5 text-slate-500" />
            <span>{t.invoicesProcessed}</span>
          </div>
          <div className="text-xl sm:text-2xl font-extrabold text-slate-900 font-mono mt-1">
            {totalInvoices}
          </div>
          <div className="text-[11px] text-slate-400 mt-1">{t.totalDocuments}</div>
        </div>

        <div className="bg-white p-4 sm:p-5 rounded-3xl border-2 border-ink shadow-pop">
          <div className="text-[11px] font-bold text-slate-400 uppercase tracking-wider">
            {t.avgInvoiceValue}
          </div>
          <div className="text-xl sm:text-2xl font-extrabold text-slate-900 font-mono mt-1">
            ₹{avgValue.toLocaleString('en-IN', { maximumFractionDigits: 0 })}
          </div>
          <div className="text-[11px] text-slate-400 mt-1">Per document</div>
        </div>

        <div className="bg-white p-4 sm:p-5 rounded-3xl border-2 border-ink shadow-pop">
          <div className="text-[11px] font-bold text-amber-700 uppercase tracking-wider flex items-center gap-1.5">
            <AlertTriangle className="w-3.5 h-3.5 text-amber-600" />
            <span>{t.needsAttention}</span>
          </div>
          <div className="text-xl sm:text-2xl font-extrabold text-amber-700 font-mono mt-1">
            {statusDist.discrepancy}
          </div>
          <div className="text-[11px] text-amber-600/90 mt-1">{t.calculationIssueDetected}</div>
        </div>
      </div>

      {/* Monthly Spending Chart */}
      <div className="bg-white rounded-3xl border-2 border-ink shadow-pop p-5 space-y-4">
        <div className="flex items-center justify-between">
          <h3 className="font-bold text-slate-900 text-sm flex items-center gap-2">
            <BarChart3 className="w-4 h-4 text-emerald-600" />
            <span>Monthly Spending</span>
          </h3>
          {isLoading && <span className="text-[11px] text-slate-400">{t.loading}</span>}
        </div>

        {monthlySpending.length > 0 ? (
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={monthlySpending} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                <XAxis dataKey="label" tick={{ fontSize: 11, fill: '#64748b' }} />
                <YAxis
                  tick={{ fontSize: 11, fill: '#64748b' }}
                  tickFormatter={(val) => `₹${Number(val).toLocaleString('en-IN')}`}
                />
                <Tooltip
                  formatter={(value: any) => [
                    `₹${Number(value || 0).toLocaleString('en-IN', { minimumFractionDigits: 2 })}`,
                    'Spend',
                  ]}
                />
                <Bar dataKey="spend" fill="#10b981" radius={[8, 8, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        ) : (
          <div className="py-10 text-center text-xs text-slate-400">
            {t.noInvoicesFound}
          </div>
        )}
      </div>

      {/* Top Vendors Spending & Invoice Distribution */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Top Vendors Table */}
        <div className="lg:col-span-2 bg-white rounded-3xl border-2 border-ink shadow-pop p-5 space-y-4">
          <h3 className="font-bold text-slate-900 text-sm flex items-center gap-2">
            <Building2 className="w-4 h-4 text-emerald-600" />
            <span>{t.topVendorsTitle}</span>
          </h3>

          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="bg-slate-50 text-slate-500 border-b border-slate-100 font-semibold">
                <tr>
                  <th className="py-2.5 px-3">Vendor / Business</th>
                  <th className="py-2.5 px-3 text-center">Invoices</th>
                  <th className="py-2.5 px-3 text-right">Total Expenditure</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {topVendors.map((v, i) => (
                  <tr key={i} className="hover:bg-slate-50/60 transition">
                    <td className="py-3 px-3 font-semibold text-slate-800">
                      {v.vendor_name}
                    </td>
                    <td className="py-3 px-3 text-center text-slate-500">
                      {v.invoice_count}
                    </td>
                    <td className="py-3 px-3 text-right font-mono font-bold text-slate-900">
                      ₹{v.spend.toLocaleString('en-IN', { minimumFractionDigits: 2 })}
                    </td>
                  </tr>
                ))}
                {topVendors.length === 0 && (
                  <tr>
                    <td colSpan={3} className="py-8 text-center text-slate-400">
                      {t.noInvoicesFound}
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>

        {/* Invoice Status Distribution */}
        <div className="bg-white rounded-3xl border-2 border-ink shadow-pop p-5 space-y-4">
          <h3 className="font-bold text-slate-900 text-sm flex items-center gap-2">
            <Receipt className="w-4 h-4 text-emerald-600" />
            <span>{t.invoiceStatusDistribution}</span>
          </h3>

          <div className="space-y-3 text-xs">
            <div className="p-3 rounded-xl bg-slate-50 border border-slate-100 flex items-center justify-between">
              <span className="text-slate-600 font-semibold">{t.mathConsistent}</span>
              <span className="font-mono font-bold text-emerald-700 bg-emerald-50 px-2 py-0.5 rounded-lg border border-emerald-200">
                {statusDist.consistent}
              </span>
            </div>

            <div className="p-3 rounded-xl bg-amber-50/70 border border-amber-200 flex items-center justify-between">
              <span className="text-amber-900 font-semibold">{t.mathDiscrepancy}</span>
              <span className="font-mono font-bold text-amber-700 bg-amber-100/70 px-2 py-0.5 rounded-lg border border-amber-300">
                {statusDist.discrepancy}
              </span>
            </div>

            <div className="p-3 rounded-xl bg-slate-50 border border-slate-100 flex items-center justify-between">
              <span className="text-slate-600 font-semibold">{t.pendingReview}</span>
              <span className="font-mono font-bold text-slate-700 bg-slate-200 px-2 py-0.5 rounded-lg">
                {statusDist.pending_review}
              </span>
            </div>

            <div className="p-3 rounded-xl bg-emerald-50/60 border border-emerald-200 flex items-center justify-between">
              <span className="text-emerald-900 font-semibold">{t.verified}</span>
              <span className="font-mono font-bold text-emerald-800 bg-emerald-100 px-2 py-0.5 rounded-lg">
                {statusDist.verified}
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* Export Action Card */}
      <div className="bg-white p-6 rounded-3xl border-2 border-ink shadow-pop space-y-5">
        <h3 className="font-bold text-slate-900 text-sm flex items-center gap-2">
          <FileSpreadsheet className="w-4 h-4 text-emerald-600" />
          <span>{t.exportTitle}</span>
        </h3>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
          <div>
            <label className="block text-slate-500 font-semibold mb-1">{t.reportType}</label>
            <select
              value={reportType}
              onChange={(e) => setReportType(e.target.value)}
              className="w-full px-3 py-2 border border-slate-200 rounded-xl text-xs bg-white focus:outline-none"
            >
              <option value="ALL_INVOICES">{t.allRecordedInvoices} & Line Items</option>
              <option value="VENDOR_SPEND">{t.topVendorsTitle}</option>
              <option value="GST_SUMMARY">{t.taxBreakdownPreview}</option>
            </select>
          </div>

          <div>
            <label className="block text-slate-500 font-semibold mb-1">{t.dateRange}</label>
            <select
              value={dateRange}
              onChange={(e) => setDateRange(e.target.value)}
              className="w-full px-3 py-2 border border-slate-200 rounded-xl text-xs bg-white focus:outline-none"
            >
              <option value="all">{t.allRecordedInvoices}</option>
              <option value="current_month">{t.currentMonth}</option>
              <option value="current_quarter">{t.currentQuarter}</option>
              <option value="current_fy">{t.currentFY}</option>
            </select>
          </div>

          <div className="flex items-end gap-2">
            <button
              onClick={() => handleExport('csv')}
              disabled={isExporting !== null}
              className="flex-1 px-4 py-2 bg-ink hover:bg-stone-700 text-white font-semibold text-xs rounded-full flex items-center justify-center gap-1.5 shadow-pop transition disabled:opacity-50"
            >
              <Download className="w-3.5 h-3.5" />
              <span>{isExporting === 'csv' ? '...' : t.downloadCSV}</span>
            </button>
            <button
              onClick={() => handleExport('xlsx')}
              disabled={isExporting !== null}
              className="flex-1 px-4 py-2 bg-white border border-slate-300 hover:bg-slate-50 text-slate-700 font-semibold text-xs rounded-xl flex items-center justify-center gap-1.5 transition disabled:opacity-50"
            >
              <FileSpreadsheet className="w-3.5 h-3.5 text-emerald-700" />
              <span>{isExporting === 'xlsx' ? '...' : t.downloadExcel}</span>
            </button>
          </div>
        </div>
      </div>

      {/* Optional GST / Tax Input Breakdown (Balanced / Collapsible) */}
      <div className="bg-white rounded-3xl border-2 border-ink shadow-pop overflow-hidden">
        <button
          type="button"
          onClick={() => setShowTaxBreakdown(!showTaxBreakdown)}
          className="w-full p-4 sm:p-5 flex items-center justify-between text-left hover:bg-slate-50/60 transition"
        >
          <div>
            <h3 className="font-bold text-slate-900 text-sm flex items-center gap-2">
              <span>{t.optionalTaxReport}</span>
            </h3>
            <p className="text-xs text-slate-400 mt-0.5">{t.taxSummarySubtitle}</p>
          </div>
          <div className="flex items-center gap-2 text-xs font-semibold text-slate-600">
            <span>{showTaxBreakdown ? 'Collapse' : 'Expand'}</span>
            {showTaxBreakdown ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
          </div>
        </button>

        {showTaxBreakdown && (
          <div className="border-t border-slate-100 overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="bg-slate-50 text-slate-600 border-b border-slate-200 font-semibold">
                <tr>
                  <th className="py-2.5 px-4">{t.taxType}</th>
                  <th className="py-2.5 px-4">{t.applicability}</th>
                  <th className="py-2.5 px-4 text-right">{t.taxableBase} (₹)</th>
                  <th className="py-2.5 px-4 text-right">{t.estimatedTax} (₹)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                <tr>
                  <td className="py-3 px-4 font-bold text-slate-900">CGST (Central GST)</td>
                  <td className="py-3 px-4 text-slate-500">Intra-State Supplies</td>
                  <td className="py-3 px-4 text-right font-mono">
                    ₹{(taxData?.cgst?.base || 0).toLocaleString('en-IN', { minimumFractionDigits: 2 })}
                  </td>
                  <td className="py-3 px-4 text-right font-mono font-bold text-emerald-700">
                    ₹{(taxData?.cgst?.tax || 0).toLocaleString('en-IN', { minimumFractionDigits: 2 })}
                  </td>
                </tr>
                <tr>
                  <td className="py-3 px-4 font-bold text-slate-900">SGST (State GST)</td>
                  <td className="py-3 px-4 text-slate-500">Intra-State Supplies</td>
                  <td className="py-3 px-4 text-right font-mono">
                    ₹{(taxData?.sgst?.base || 0).toLocaleString('en-IN', { minimumFractionDigits: 2 })}
                  </td>
                  <td className="py-3 px-4 text-right font-mono font-bold text-emerald-700">
                    ₹{(taxData?.sgst?.tax || 0).toLocaleString('en-IN', { minimumFractionDigits: 2 })}
                  </td>
                </tr>
                <tr>
                  <td className="py-3 px-4 font-bold text-slate-900">IGST (Integrated GST)</td>
                  <td className="py-3 px-4 text-slate-500">Inter-State Supplies</td>
                  <td className="py-3 px-4 text-right font-mono">
                    ₹{(taxData?.igst?.base || 0).toLocaleString('en-IN', { minimumFractionDigits: 2 })}
                  </td>
                  <td className="py-3 px-4 text-right font-mono font-bold text-emerald-700">
                    ₹{(taxData?.igst?.tax || 0).toLocaleString('en-IN', { minimumFractionDigits: 2 })}
                  </td>
                </tr>
              </tbody>
              <tfoot className="bg-slate-50 font-bold border-t border-slate-200 text-slate-900">
                <tr>
                  <td colSpan={3} className="py-3 px-4 text-right">{t.totalInvoicedTax}</td>
                  <td className="py-3 px-4 text-right font-mono text-emerald-700">
                    ₹{(taxData?.total_tax || 0).toLocaleString('en-IN', { minimumFractionDigits: 2 })}
                  </td>
                </tr>
              </tfoot>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};
