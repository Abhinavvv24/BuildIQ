import React, { useState } from 'react';
import {
  LayoutDashboard,
  FolderKanban,
  Boxes,
  Calculator,
  Package,
  FileSpreadsheet,
  Coins,
  Receipt,
  ShieldCheck,
  GitCompare,
  Sparkles,
  Truck,
  Leaf,
  FileImage,
  FileDown,
  Settings,
  Sun,
  Moon,
  RefreshCw,
  Menu,
  X,
  Building2,
} from 'lucide-react';
import type { NavPageId, Project } from '../types';

export const NAV_ITEMS: Array<{ id: NavPageId; label: string; icon: React.ReactNode }> = [
  { id: 'dashboard', label: 'Dashboard', icon: <LayoutDashboard className="w-4 h-4" /> },
  { id: 'projects', label: 'Projects', icon: <FolderKanban className="w-4 h-4" /> },
  { id: 'elements', label: 'Building Elements', icon: <Boxes className="w-4 h-4" /> },
  { id: 'quantities', label: 'Quantity Calculator', icon: <Calculator className="w-4 h-4" /> },
  { id: 'materials', label: 'Material Calculator', icon: <Package className="w-4 h-4" /> },
  { id: 'boq', label: 'BOQ Generator', icon: <FileSpreadsheet className="w-4 h-4" /> },
  { id: 'rates', label: 'Rate Analysis', icon: <Coins className="w-4 h-4" /> },
  { id: 'costs', label: 'Cost Estimation', icon: <Receipt className="w-4 h-4" /> },
  { id: 'validation', label: 'Audit & Validation', icon: <ShieldCheck className="w-4 h-4" /> },
  { id: 'scenarios', label: 'Scenario Lab', icon: <GitCompare className="w-4 h-4" /> },
  { id: 'optimization', label: 'Material Optimization', icon: <Sparkles className="w-4 h-4" /> },
  { id: 'procurement', label: 'Procurement Planner', icon: <Truck className="w-4 h-4" /> },
  { id: 'carbon', label: 'Carbon Intelligence', icon: <Leaf className="w-4 h-4" /> },
  { id: 'drawings', label: 'Drawing Intelligence', icon: <FileImage className="w-4 h-4" /> },
  { id: 'reports', label: 'Reports', icon: <FileDown className="w-4 h-4" /> },
  { id: 'settings', label: 'Settings', icon: <Settings className="w-4 h-4" /> },
];

interface LayoutProps {
  activePage: NavPageId;
  onNavigate: (page: NavPageId) => void;
  projects: Project[];
  activeProjectId: number | null;
  onSelectProject: (id: number) => void;
  onRecalculateAll: () => void;
  recalculating: boolean;
  darkMode: boolean;
  onToggleDark: () => void;
  children: React.ReactNode;
}

export const Layout: React.FC<LayoutProps> = ({
  activePage,
  onNavigate,
  projects,
  activeProjectId,
  onSelectProject,
  onRecalculateAll,
  recalculating,
  darkMode,
  onToggleDark,
  children,
}) => {
  const [mobileOpen, setMobileOpen] = useState(false);

  const sidebarContent = (
    <div className="flex flex-col h-full bg-slate-900 text-slate-200 border-r border-slate-800">
      <div className="px-4 py-4 border-b border-slate-800 flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-lg bg-blue-600 flex items-center justify-center text-white shadow-sm">
            <Building2 className="w-4 h-4" />
          </div>
          <div>
            <div className="font-bold text-sm tracking-tight text-white">BuildIQ</div>
            <div className="text-[10px] text-slate-400 tracking-wide">Calculate. Verify. Optimize.</div>
          </div>
        </div>
        <button
          onClick={() => setMobileOpen(false)}
          className="lg:hidden p-1 text-slate-400 hover:text-white"
          aria-label="Close navigation"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      <nav className="flex-1 overflow-y-auto px-2.5 py-3 space-y-0.5">
        {NAV_ITEMS.map((item) => {
          const isActive = activePage === item.id;
          return (
            <button
              key={item.id}
              onClick={() => {
                onNavigate(item.id);
                setMobileOpen(false);
              }}
              className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-xs font-medium transition-colors cursor-pointer ${
                isActive
                  ? 'bg-blue-600 text-white shadow-xs'
                  : 'text-slate-300 hover:bg-slate-800/80 hover:text-white'
              }`}
            >
              {item.icon}
              <span>{item.label}</span>
            </button>
          );
        })}
      </nav>

      <div className="p-3 border-t border-slate-800 text-[11px] text-slate-400">
        <div className="font-medium text-slate-300">Engineering Accuracy Mode</div>
        <div className="mt-0.5">Indicative assumptions &amp; sample rates clearly flagged.</div>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-slate-100">
      {/* Desktop sidebar */}
      <aside className="hidden lg:block w-60 shrink-0 sticky top-0 h-screen">{sidebarContent}</aside>

      {/* Mobile drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="w-64 h-full">{sidebarContent}</div>
          <div className="flex-1 bg-slate-950/50" onClick={() => setMobileOpen(false)} />
        </div>
      )}

      {/* Main content column */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="sticky top-0 z-30 h-14 px-4 lg:px-6 border-b border-slate-200 dark:border-slate-800 bg-white/95 dark:bg-slate-900/95 backdrop-blur-xs flex items-center justify-between gap-3">
          <div className="flex items-center gap-3 min-w-0">
            <button
              onClick={() => setMobileOpen(true)}
              className="lg:hidden p-1.5 rounded-lg border border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300"
              aria-label="Open navigation"
            >
              <Menu className="w-4 h-4" />
            </button>
            <div className="flex items-center gap-2 min-w-0">
              <span className="text-xs font-medium text-slate-500 dark:text-slate-400 hidden sm:inline">
                Active Project:
              </span>
              <select
                value={activeProjectId ?? ''}
                onChange={(e) => onSelectProject(Number(e.target.value))}
                className="text-xs sm:text-sm font-medium rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 px-2.5 py-1.5 text-slate-900 dark:text-slate-100 max-w-[240px] sm:max-w-xs truncate"
              >
                {projects.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name} ({p.code})
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="flex items-center gap-2">
            {activeProjectId && (
              <button
                onClick={onRecalculateAll}
                disabled={recalculating}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-blue-600 hover:bg-blue-700 disabled:opacity-60 text-white transition-colors cursor-pointer"
                title="Recalculate quantities, materials, BOQ, cost, validation & procurement"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${recalculating ? 'animate-spin' : ''}`} />
                <span className="hidden sm:inline">{recalculating ? 'Recalculating...' : 'Recalculate Pipeline'}</span>
              </button>
            )}
            <button
              onClick={onToggleDark}
              className="p-2 rounded-lg border border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors cursor-pointer"
              title={darkMode ? 'Switch to Light Mode' : 'Switch to Dark Mode'}
            >
              {darkMode ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            </button>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-6 max-w-[1600px] w-full mx-auto">{children}</main>
      </div>
    </div>
  );
};
