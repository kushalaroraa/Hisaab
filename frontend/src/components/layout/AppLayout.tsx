import React, { useState } from 'react';
import { Outlet, NavLink } from 'react-router-dom';
import { useLanguage } from '../../context/LanguageContext';
import { Sidebar } from './Sidebar';
import { Navbar } from './Navbar';
import { LayoutDashboard, ScanLine, Receipt, BarChart3 } from 'lucide-react';

export const AppLayout: React.FC<{ children?: React.ReactNode }> = ({ children }) => {
  const { t } = useLanguage();
  const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);

  return (
    <div className="min-h-screen flex w-full">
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
          {children ?? <Outlet />}
        </main>
      </div>

      {/* Native-Feel Mobile Bottom Navigation Bar */}
      <nav className="fixed bottom-0 inset-x-0 bg-cream/95 backdrop-blur-md border-t-2 border-ink z-40 lg:hidden flex items-center justify-around py-2 px-3 shadow-lg">
        <NavLink
          to="/"
          className={({ isActive }) =>
            `flex flex-col items-center gap-1 text-[10px] font-semibold ${
              isActive ? 'text-ink' : 'text-stone-400 hover:text-ink'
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
          <div className="w-12 h-12 rounded-full bg-blush-400 text-ink border-2 border-ink flex items-center justify-center shadow-pop">
            <ScanLine className="w-5 h-5" />
          </div>
          <span className="text-[10px] font-bold text-ink mt-1">{t.navScanInvoice}</span>
        </NavLink>

        <NavLink
          to="/invoices"
          className={({ isActive }) =>
            `flex flex-col items-center gap-1 text-[10px] font-semibold ${
              isActive ? 'text-ink' : 'text-stone-400 hover:text-ink'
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
              isActive ? 'text-ink' : 'text-stone-400 hover:text-ink'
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
