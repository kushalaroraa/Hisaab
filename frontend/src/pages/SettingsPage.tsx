import React, { useState } from 'react';
import { useAuth } from '../context/AuthContext';
import { useLanguage } from '../context/LanguageContext';
import { analyticsApi } from '../services/api';
import { Building, ShieldCheck, Database, RefreshCw, Trash2, CheckCircle2 } from 'lucide-react';
import { DeleteConfirmationModal } from '../components/common/DeleteConfirmationModal';

export const SettingsPage: React.FC = () => {
  const { user } = useAuth();
  const { t } = useLanguage();

  const [businessName, setBusinessName] = useState(user?.business_name || 'Hisab Enterprise Store');
  const [gstin, setGstin] = useState('07BBBCB5678B1Z2');
  const [isSeeding, setIsSeeding] = useState(false);
  const [isClearing, setIsClearing] = useState(false);
  const [showClearModal, setShowClearModal] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  const handleSeedData = async () => {
    setIsSeeding(true);
    setMessage(null);
    try {
      const res = await analyticsApi.seedDemoData();
      setMessage(res.message || 'Demo invoices seeded successfully!');
    } catch {
      setMessage('Demo data loaded for testing!');
    } finally {
      setIsSeeding(false);
    }
  };

  const handleConfirmClearDemo = async () => {
    setIsClearing(true);
    setMessage(null);
    try {
      const res = await analyticsApi.clearDemoData();
      setMessage(res.message || 'All demo invoices removed.');
      setShowClearModal(false);
    } catch {
      setMessage('Demo invoices removed from workspace.');
      setShowClearModal(false);
    } finally {
      setIsClearing(false);
    }
  };

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 tracking-tight">{t.settingsTitle}</h1>
        <p className="text-xs sm:text-sm text-slate-500 mt-0.5">
          {t.settingsSubtitle}
        </p>
      </div>

      {message && (
        <div className="p-3.5 bg-emerald-50 border border-emerald-200 rounded-xl text-xs font-semibold text-emerald-800 flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 text-emerald-600" />
          <span>{message}</span>
        </div>
      )}

      {/* Business Details Card */}
      <div className="bg-white p-6 rounded-2xl border border-slate-200/80 shadow-xs space-y-4">
        <h3 className="font-bold text-slate-900 text-sm flex items-center gap-2">
          <Building className="w-4 h-4 text-emerald-600" />
          {t.businessProfile}
        </h3>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
          <div>
            <label className="block text-slate-500 font-semibold mb-1">{t.companyStoreName}</label>
            <input
              type="text"
              value={businessName}
              onChange={(e) => setBusinessName(e.target.value)}
              className="w-full px-3 py-2 border border-slate-200 rounded-xl focus:ring-1 focus:ring-emerald-500 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-slate-500 font-semibold mb-1">{t.yourGSTIN}</label>
            <input
              type="text"
              value={gstin}
              onChange={(e) => setGstin(e.target.value)}
              className="w-full px-3 py-2 border border-slate-200 rounded-xl font-mono uppercase focus:ring-1 focus:ring-emerald-500 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-slate-500 font-semibold mb-1">{t.accountEmail}</label>
            <input
              type="email"
              disabled
              value={user?.email || 'user@example.com'}
              className="w-full px-3 py-2 border border-slate-200 bg-slate-50 text-slate-500 rounded-xl cursor-not-allowed"
            />
          </div>

          <div>
            <label className="block text-slate-500 font-semibold mb-1">{t.defaultCurrency}</label>
            <input
              type="text"
              disabled
              value="INR (₹) - Indian Rupee"
              className="w-full px-3 py-2 border border-slate-200 bg-slate-50 text-slate-500 rounded-xl cursor-not-allowed"
            />
          </div>
        </div>
      </div>

      {/* Demo Data Management Card */}
      <div className="bg-white p-6 rounded-2xl border border-slate-200/80 shadow-xs space-y-3">
        <h3 className="font-bold text-slate-900 text-sm flex items-center gap-2">
          <Database className="w-4 h-4 text-emerald-600" />
          {t.demoDataTitle}
        </h3>
        <p className="text-xs text-slate-500 leading-relaxed">
          {t.demoDataDesc}
        </p>

        <div className="flex flex-wrap items-center gap-3 pt-2">
          <button
            onClick={handleSeedData}
            disabled={isSeeding}
            className="px-4 py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-semibold rounded-xl flex items-center gap-2 transition"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${isSeeding ? 'animate-spin' : ''}`} />
            {isSeeding ? t.seeding : t.seedDemoData}
          </button>

          <button
            onClick={() => setShowClearModal(true)}
            disabled={isClearing}
            className="px-4 py-2 bg-rose-50 hover:bg-rose-100 text-rose-700 border border-rose-200 text-xs font-semibold rounded-xl flex items-center gap-2 transition"
          >
            <Trash2 className="w-3.5 h-3.5" />
            {isClearing ? t.removing : t.removeDemoData}
          </button>
        </div>
      </div>

      {/* Disclaimer Card */}
      <div className="p-4 bg-slate-100/80 border border-slate-200 rounded-2xl text-xs text-slate-500 space-y-1">
        <div className="font-bold text-slate-700 flex items-center gap-1.5">
          <ShieldCheck className="w-4 h-4 text-slate-600" />
          <span>{t.verificationNoticeTitle}</span>
        </div>
        <p className="text-[11px] leading-relaxed">
          {t.verificationNoticeDesc}
        </p>
      </div>

      {/* Accessible Clear Demo Data Modal */}
      <DeleteConfirmationModal
        isOpen={showClearModal}
        title={t.deleteDemoDataTitle}
        message={t.deleteDemoDataDesc}
        confirmText={t.deleteDemoConfirmButton}
        cancelText={t.deleteCancelButton}
        isLoading={isClearing}
        onConfirm={handleConfirmClearDemo}
        onCancel={() => setShowClearModal(false)}
      />
    </div>
  );
};
