import React, { useState } from 'react';
import { Outlet, NavLink } from 'react-router-dom';
import { useLanguage } from '../../context/LanguageContext';
import { Sidebar } from './Sidebar';
import { Navbar } from './Navbar';
import { LayoutDashboard, ScanLine, Receipt, BarChart3 } from 'lucide-react';

export const AppLayout: React.FC = () => {
  const { t } = useLanguage();
  const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);

  return (
    <div className="min-h-screen bg-slate-50 flex w-full">
      {/* Desktop Navigation Sidebar */}
      <Sidebar
        isCollapsed={isSidebarCollapsed}
        onToggleCollapse={() => setIsSidebarCollapsed(!isSidebarCollapsed)}
        isMobileOpen={isMobileMenuOpen}
        onCloseMobile={() => setIsMobileMenuOpen(false)}
      />

      {/* Main App Container */}
      <div className="flex-1 flex flex-col min-w-0 pb-16 lg:pb-0">
        <Navbar onToggleMobileMenu={() => setIsMobileMenuOpen(true)} />

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-5xl w-full mx-auto">
          <Outlet />
        </main>
      </div>

      {/* Native-Feel Mobile Bottom Navigation Bar */}
      <nav className="fixed bottom-0 inset-x-0 bg-white/95 backdrop-blur-md border-t border-slate-200/80 z-40 lg:hidden flex items-center justify-around py-2 px-3 shadow-lg">
        <NavLink
          to="/"
          className={({ isActive }) =>
            `flex flex-col items-center gap-1 text-[10px] font-semibold ${
              isActive ? 'text-emerald-700' : 'text-slate-400 hover:text-slate-600'
            }`
          }
        >
          <LayoutDashboard className="w-5 h-5" />
          <span>{t.navHome}</span>
        </NavLink>

        <NavLink
          to="/upload"
          className="flex flex-col items-center -mt-5"
        >
          <div className="w-12 h-12 rounded-full bg-emerald-600 text-white flex items-center justify-center shadow-lg shadow-emerald-600/30">
            <ScanLine className="w-5 h-5" />
          </div>
          <span className="text-[10px] font-bold text-emerald-800 mt-1">{t.navScanInvoice}</span>
        </NavLink>

        <NavLink
          to="/invoices"
          className={({ isActive }) =>
            `flex flex-col items-center gap-1 text-[10px] font-semibold ${
              isActive ? 'text-emerald-700' : 'text-slate-400 hover:text-slate-600'
            }`
          }
        >
          <Receipt className="w-5 h-5" />
          <span>{t.navInvoices}</span>
        </NavLink>

        <NavLink
          to="/reports"
          className={({ isActive }) =>
            `flex flex-col items-center gap-1 text-[10px] font-semibold ${
              isActive ? 'text-emerald-700' : 'text-slate-400 hover:text-slate-600'
            }`
          }
        >
          <BarChart3 className="w-5 h-5" />
          <span>{t.navReports}</span>
        </NavLink>
      </nav>
    </div>
  );
};
