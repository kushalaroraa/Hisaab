import React from 'react';
import { NavLink } from 'react-router-dom';
import { useLanguage } from '../../context/LanguageContext';
import { Logo } from '../common/Logo';
import {
  LayoutDashboard,
  Receipt,
  ScanLine,
  BarChart3,
  Settings,
  ChevronLeft,
  ChevronRight,
} from 'lucide-react';

interface SidebarProps {
  isCollapsed: boolean;
  onToggleCollapse: () => void;
  isMobileOpen: boolean;
  onCloseMobile: () => void;
}

export const Sidebar: React.FC<SidebarProps> = ({
  isCollapsed,
  onToggleCollapse,
  isMobileOpen,
  onCloseMobile,
}) => {
  const { t } = useLanguage();

  const navItems = [
    { label: t.navHome, path: '/', icon: LayoutDashboard },
    { label: t.navScanInvoice, path: '/upload', icon: ScanLine, highlight: true },
    { label: t.navInvoices, path: '/invoices', icon: Receipt },
    { label: t.navReports, path: '/reports', icon: BarChart3 },
    { label: t.navSettings, path: '/settings', icon: Settings },
  ];

  const content = (
    <div className="flex flex-col h-full bg-cream/90 backdrop-blur border-r-2 border-ink select-none">
      {/* Brand header */}
      <div className="h-16 flex items-center justify-between px-4 border-b-2 border-ink">
        {!isCollapsed ? (
          <div className="flex items-center gap-2.5">
            <Logo size="sm" />
            <div>
              <span className="font-display font-extrabold text-ink tracking-tight text-lg">{t.brandName}</span>
              <span className="text-[10px] text-stone-500 font-semibold block leading-none">
                {t.brandSubtitle}
              </span>
            </div>
          </div>
        ) : (
          <div className="mx-auto">
            <Logo size="sm" />
          </div>
        )}
        <button
          onClick={onToggleCollapse}
          className="hidden lg:flex p-1.5 rounded-lg text-slate-400 hover:text-slate-600 hover:bg-slate-100 transition"
          title={isCollapsed ? 'Expand' : 'Collapse'}
        >
          {isCollapsed ? <ChevronRight className="w-4 h-4" /> : <ChevronLeft className="w-4 h-4" />}
        </button>
      </div>

      {/* Prominent Scan Action Button */}
      <div className="p-3">
        <NavLink
          to="/upload"
          onClick={onCloseMobile}
          className={`flex items-center justify-center gap-2 py-2.5 px-3 font-semibold text-xs transition-all shadow-pop ${
            isCollapsed
              ? 'pop-btn bg-blush-400 !text-ink hover:bg-blush-200'
              : 'pop-btn bg-blush-400 !text-ink hover:bg-blush-200 w-full'
          }`}
          title={t.navScanInvoice}
        >
          <ScanLine className="w-4 h-4" />
          {!isCollapsed && <span>{t.navScanInvoice}</span>}
        </NavLink>
      </div>

      {/* Navigation links */}
      <nav className="flex-1 px-3 py-2 space-y-1 overflow-y-auto">
        {navItems.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.path}
              to={item.path}
              onClick={onCloseMobile}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2.5 rounded-full text-xs font-semibold transition-colors ${
                  isActive
                    ? 'bg-butter-100 text-ink border-2 border-ink shadow-pop'
                    : 'border-2 border-transparent text-stone-600 hover:text-ink hover:bg-white/70'
                } ${isCollapsed ? 'justify-center px-2' : ''}`
              }
              title={isCollapsed ? item.label : undefined}
            >
              <Icon className="w-4 h-4 flex-shrink-0" />
              {!isCollapsed && <span>{item.label}</span>}
            </NavLink>
          );
        })}
      </nav>
    </div>
  );

  return (
    <>
      <aside
        className={`hidden lg:block transition-all duration-200 ease-in-out ${
          isCollapsed ? 'w-20' : 'w-60'
        } flex-shrink-0`}
      >
        <div
          className="fixed top-0 bottom-0 h-full z-20 transition-all duration-200 ease-in-out"
          style={{ width: isCollapsed ? '5rem' : '15rem' }}
        >
          {content}
        </div>
      </aside>

      {isMobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div
            className="fixed inset-0 bg-slate-900/40 backdrop-blur-xs transition-opacity"
            onClick={onCloseMobile}
          />
          <div className="relative w-64 max-w-xs h-full bg-white z-10 shadow-2xl">
            {content}
          </div>
        </div>
      )}
    </>
  );
};
