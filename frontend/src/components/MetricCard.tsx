import React from 'react';

interface MetricCardProps {
  title: string;
  value: string | number;
  subtitle?: string;
  icon?: React.ReactNode;
  accent?: 'blue' | 'emerald' | 'amber' | 'rose' | 'slate';
}

const ACCENT_CLASSES: Record<string, string> = {
  blue: 'bg-blue-50 text-blue-600 dark:bg-blue-950/50 dark:text-blue-400',
  emerald: 'bg-emerald-50 text-emerald-600 dark:bg-emerald-950/50 dark:text-emerald-400',
  amber: 'bg-amber-50 text-amber-600 dark:bg-amber-950/50 dark:text-amber-400',
  rose: 'bg-rose-50 text-rose-600 dark:bg-rose-950/50 dark:text-rose-400',
  slate: 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300',
};

export const MetricCard: React.FC<MetricCardProps> = ({ title, value, subtitle, icon, accent = 'blue' }) => (
  <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 shadow-xs">
    <div className="flex items-start justify-between gap-2">
      <div>
        <div className="text-xs font-medium text-slate-500 dark:text-slate-400">{title}</div>
        <div className="mt-1.5 text-2xl font-bold tracking-tight text-slate-900 dark:text-slate-50 font-mono">
          {value}
        </div>
        {subtitle && <div className="mt-1 text-xs text-slate-500 dark:text-slate-400">{subtitle}</div>}
      </div>
      {icon && <div className={`p-2 rounded-lg ${ACCENT_CLASSES[accent]}`}>{icon}</div>}
    </div>
  </div>
);
