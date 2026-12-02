import React, { useEffect, useState } from 'react';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
} from 'recharts';
import {
  Building2,
  Coins,
  Layers,
  AlertTriangle,
  CheckCircle2,
  Boxes,
  ArrowRight,
} from 'lucide-react';
import { api, fmtCurrency, fmtNum } from '../api/client';
import { MetricCard } from '../components/MetricCard';
import { WhyButton } from '../components/WhyButton';
import type { NavPageId } from '../types';

interface DashboardData {
  kpis: {
    total_projects: number;
    active_projects: number;
    total_estimated_value: number;
    total_concrete_m3: number;
    total_material_lines: number;
    boq_completion_pct: number;
    pending_validation_issues: number;
  };
  recent_projects: Array<{
    id: number;
    name: string;
    code: string;
    location: string;
    building_type: string;
    num_floors: number;
    built_up_area_sqm: number;
    status: string;
    is_demo: boolean;
  }>;
  recent_calculations: Array<{
    id: number;
    project_id: number;
    activity_type: string;
    description: string;
    net_quantity: number;
    unit: string;
    trace_id: number | null;
    calculated_at: string | null;
  }>;
  project_cost_distribution: Array<{
    project_id: number;
    project_name: string;
    code: string;
    estimated_cost: number;
    direct_subtotal: number;
  }>;
  material_consumption: Array<{
    material_code: string;
    material_name: string;
    unit: string;
    final_quantity: number;
  }>;
}

interface DashboardPageProps {
  onSelectProject: (id: number) => void;
  onNavigate: (page: NavPageId) => void;
  onOpenTrace: (traceId: number) => void;
  refreshTick: number;
}

export const DashboardPage: React.FC<DashboardPageProps> = ({
  onSelectProject,
  onNavigate,
  onOpenTrace,
  refreshTick,
}) => {
  const [data, setData] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setLoading(true);
    api
      .get<DashboardData>('/api/dashboard')
      .then(setData)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [refreshTick]);

  if (loading) return <div className="py-12 text-center text-sm text-slate-500">Loading BuildIQ dashboard...</div>;
  if (error || !data) {
    return <div className="p-4 rounded-lg bg-red-50 dark:bg-red-950/40 text-red-700 dark:text-red-300 text-sm">{error || 'Failed to load dashboard'}</div>;
  }

  const { kpis } = data;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-slate-50">Engineering Portfolio Dashboard</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Real-time overview of active estimates, concrete takeoffs, BOQ readiness, and validation health.
          </p>
        </div>
        <button
          onClick={() => onNavigate('projects')}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 cursor-pointer"
        >
          Manage Projects <ArrowRight className="w-3.5 h-3.5" />
        </button>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <MetricCard
          title="Portfolio Estimated Value"
          value={fmtCurrency(kpis.total_estimated_value)}
          subtitle={`${kpis.active_projects} active / ${kpis.total_projects} total projects`}
          icon={<Coins className="w-5 h-5" />}
          accent="blue"
        />
        <MetricCard
          title="Total Concrete Volume"
          value={`${fmtNum(kpis.total_concrete_m3, 2)} m³`}
          subtitle={`${kpis.total_material_lines} material calculation lines`}
          icon={<Layers className="w-5 h-5" />}
          accent="emerald"
        />
        <MetricCard
          title="BOQ Completion"
          value={`${kpis.boq_completion_pct}%`}
          subtitle="Active projects with generated BOQ"
          icon={<CheckCircle2 className="w-5 h-5" />}
          accent="slate"
        />
        <MetricCard
          title="Pending Validation Issues"
          value={kpis.pending_validation_issues}
          subtitle="Click Audit & Validation to inspect"
          icon={<AlertTriangle className="w-5 h-5" />}
          accent={kpis.pending_validation_issues > 0 ? 'amber' : 'emerald'}
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
          <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100 mb-1">
            Project Cost Distribution (INR)
          </h2>
          <p className="text-xs text-slate-500 dark:text-slate-400 mb-4">Direct BOQ subtotal vs total estimated project value</p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.project_cost_distribution}>
                <CartesianGrid strokeDasharray="3 3" stroke="#cbd5e1" opacity={0.3} />
                <XAxis dataKey="code" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} tickFormatter={(v) => `₹${(v / 100000).toFixed(1)}L`} />
                <Tooltip formatter={(val) => fmtCurrency(Number(val ?? 0))} />
                <Bar dataKey="direct_subtotal" name="Direct BOQ" fill="#64748b" radius={[4, 4, 0, 0]} />
                <Bar dataKey="estimated_cost" name="Total Estimate (incl. Tax/OH)" fill="#2563eb" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
          <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100 mb-1">
            Key Material Consumption (Wastage-Adjusted)
          </h2>
          <p className="text-xs text-slate-500 dark:text-slate-400 mb-4">Top material quantities across active projects</p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.material_consumption.slice(0, 7)} layout="vertical">
                <CartesianGrid strokeDasharray="3 3" stroke="#cbd5e1" opacity={0.3} />
                <XAxis type="number" tick={{ fontSize: 11 }} />
                <YAxis dataKey="material_code" type="category" width={115} tick={{ fontSize: 11 }} />
                <Tooltip formatter={(val, _n, props) => `${fmtNum(Number(val ?? 0))} ${props?.payload?.unit || ''}`} />
                <Bar dataKey="final_quantity" name="Final Requirement" fill="#059669" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100 flex items-center gap-2">
              <Building2 className="w-4 h-4 text-blue-600" /> Recent Projects
            </h2>
            <button onClick={() => onNavigate('projects')} className="text-xs text-blue-600 hover:underline cursor-pointer">
              View all
            </button>
          </div>
          <div className="space-y-2.5">
            {data.recent_projects.map((p) => (
              <div
                key={p.id}
                className="flex items-center justify-between p-3 rounded-lg border border-slate-200 dark:border-slate-800 hover:bg-slate-50 dark:hover:bg-slate-800/50 transition-colors"
              >
                <div>
                  <div className="text-sm font-semibold text-slate-900 dark:text-slate-100 flex items-center gap-2">
                    {p.name}
                    {p.is_demo && (
                      <span className="px-1.5 py-0.5 text-[10px] rounded bg-blue-100 text-blue-700 dark:bg-blue-950 dark:text-blue-300">
                        DEMO
                      </span>
                    )}
                  </div>
                  <div className="text-xs text-slate-500 dark:text-slate-400">
                    {p.code} • {p.location || 'N/A'} • {p.num_floors} Floors • {p.built_up_area_sqm} m²
                  </div>
                </div>
                <button
                  onClick={() => {
                    onSelectProject(p.id);
                    onNavigate('elements');
                  }}
                  className="px-2.5 py-1 rounded-md text-xs font-medium bg-slate-100 dark:bg-slate-800 hover:bg-blue-600 hover:text-white transition-colors cursor-pointer"
                >
                  Open
                </button>
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100 flex items-center gap-2">
              <Boxes className="w-4 h-4 text-emerald-600" /> Recent Quantity Calculations
            </h2>
            <button onClick={() => onNavigate('quantities')} className="text-xs text-blue-600 hover:underline cursor-pointer">
              Calculator
            </button>
          </div>
          <div className="divide-y divide-slate-200 dark:divide-slate-800">
            {data.recent_calculations.map((c) => (
              <div key={c.id} className="py-2.5 flex items-center justify-between gap-2">
                <div className="min-w-0">
                  <div className="text-xs font-medium text-slate-800 dark:text-slate-200 truncate">{c.description}</div>
                  <div className="text-[11px] text-slate-500 uppercase">{c.activity_type}</div>
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  <span className="text-xs font-mono font-semibold text-slate-900 dark:text-slate-100">
                    {fmtNum(c.net_quantity, 3)} {c.unit}
                  </span>
                  <WhyButton traceId={c.trace_id} onOpen={onOpenTrace} />
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
