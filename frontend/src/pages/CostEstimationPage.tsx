import React, { useEffect, useState } from 'react';
import { PieChart, Pie, Cell, Tooltip, ResponsiveContainer, BarChart, Bar, XAxis, YAxis, CartesianGrid } from 'recharts';
import { Save } from 'lucide-react';
import { api, fmtCurrency, fmtNum } from '../api/client';
import { MetricCard } from '../components/MetricCard';
import { WhyButton } from '../components/WhyButton';
import type { CostSummary } from '../types';

const COLORS = ['#2563eb', '#059669', '#d97706', '#64748b'];

interface Props {
  projectId: number | null;
  onOpenTrace: (traceId: number) => void;
  onProjectChanged: () => void;
}

export const CostEstimationPage: React.FC<Props> = ({ projectId, onOpenTrace, onProjectChanged }) => {
  const [cost, setCost] = useState<CostSummary | null>(null);
  const [comparison, setComparison] = useState<Array<{ project_id: number; project_name: string; code: string; grand_total: number; cost_per_sqm: number }>>([]);
  const [cfg, setCfg] = useState({ overhead_pct: 10, contingency_pct: 5, tax_pct: 18, profit_margin_pct: 0, other_charges_flat: 0, other_charges_label: '' });
  const [saving, setSaving] = useState(false);

  const load = async () => {
    if (!projectId) return;
    const [cRes, cmpRes] = await Promise.all([
      api.get<CostSummary>(`/api/projects/${projectId}/cost`),
      api.get<typeof comparison>('/api/costs/compare'),
    ]);
    setCost(cRes);
    setCfg(cRes.config);
    setComparison(cmpRes);
  };

  useEffect(() => {
    load();
  }, [projectId]);

  const saveConfig = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!projectId) return;
    setSaving(true);
    try {
      const updated = await api.put<CostSummary>(`/api/projects/${projectId}/cost/config`, cfg);
      setCost(updated);
      onProjectChanged();
    } finally {
      setSaving(false);
    }
  };

  if (!projectId) return <div className="text-sm text-slate-500">Select a project first.</div>;
  if (!cost) return <div className="py-10 text-center text-sm text-slate-500">Loading cost estimation...</div>;

  const compPie = [
    { name: 'Material', value: cost.components.material },
    { name: 'Labour', value: cost.components.labour },
    { name: 'Equipment', value: cost.components.equipment },
    { name: 'Other', value: cost.components.other },
  ].filter((x) => x.value > 0);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-slate-50">Cost Estimation</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Component-level breakdown, configurable overheads/contingency/taxes, cost per m², and cross-project comparison.
          </p>
        </div>
        <WhyButton traceId={cost.trace_id} onOpen={onOpenTrace} label="WHY? Total Cost" />
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <MetricCard title="Direct BOQ Subtotal" value={fmtCurrency(cost.direct_subtotal)} subtitle="Before markups & taxes" accent="slate" />
        <MetricCard title="Pre-Tax Total" value={fmtCurrency(cost.pre_tax_total)} subtitle={`OH + Cont + Margin + Flat`} accent="amber" />
        <MetricCard title="Final Estimated Cost" value={fmtCurrency(cost.grand_total)} subtitle={`Incl. ${cost.config.tax_pct}% tax (${fmtCurrency(cost.tax_amount)})`} accent="blue" />
        <MetricCard title="Cost per m²" value={`${fmtCurrency(cost.cost_per_sqm)}/m²`} subtitle={`Built-up area: ${fmtNum(cost.built_up_area_sqm, 1)} m²`} accent="emerald" />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <form onSubmit={saveConfig} className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-3 text-xs">
          <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">Configurable Overheads &amp; Taxes</h2>
          <label className="block space-y-1">
            <span>Overheads (%)</span>
            <input type="number" step="0.1" value={cfg.overhead_pct} onChange={(e) => setCfg({ ...cfg, overhead_pct: Number(e.target.value) })} className="w-full px-3 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 font-mono" />
          </label>
          <label className="block space-y-1">
            <span>Contingency (%)</span>
            <input type="number" step="0.1" value={cfg.contingency_pct} onChange={(e) => setCfg({ ...cfg, contingency_pct: Number(e.target.value) })} className="w-full px-3 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 font-mono" />
          </label>
          <label className="block space-y-1">
            <span>Contractor Margin (%)</span>
            <input type="number" step="0.1" value={cfg.profit_margin_pct} onChange={(e) => setCfg({ ...cfg, profit_margin_pct: Number(e.target.value) })} className="w-full px-2 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 font-mono" />
          </label>
          <label className="block space-y-1">
            <span>Flat Charges ({cost.config.other_charges_label})</span>
            <input type="number" step="100" value={cfg.other_charges_flat} onChange={(e) => setCfg({ ...cfg, other_charges_flat: Number(e.target.value) })} className="w-full px-3 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 font-mono" />
          </label>
          <label className="block space-y-1">
            <span>Applicable Taxes / GST (%)</span>
            <input type="number" step="0.1" value={cfg.tax_pct} onChange={(e) => setCfg({ ...cfg, tax_pct: Number(e.target.value) })} className="w-full px-3 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 font-mono" />
          </label>
          <button type="submit" disabled={saving} className="w-full inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-white font-semibold cursor-pointer">
            <Save className="w-3.5 h-3.5" /> {saving ? 'Updating...' : 'Apply & Recalculate'}
          </button>
        </form>

        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
          <h2 className="text-sm font-semibold mb-2">Direct Cost Split (No Double-Counting)</h2>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={compPie} dataKey="value" nameKey="name" innerRadius={48} outerRadius={80} paddingAngle={3}>
                  {compPie.map((_e, idx) => (
                    <Cell key={idx} fill={COLORS[idx % COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip formatter={(val) => fmtCurrency(Number(val ?? 0))} />
              </PieChart>
            </ResponsiveContainer>
          </div>
          <div className="grid grid-cols-2 gap-2 text-xs mt-2">
            {compPie.map((c, idx) => (
              <div key={c.name} className="flex items-center justify-between p-2 rounded bg-slate-50 dark:bg-slate-800/50">
                <span className="flex items-center gap-1.5">
                  <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: COLORS[idx % COLORS.length] }} />
                  {c.name}
                </span>
                <span className="font-mono font-semibold">{fmtCurrency(c.value)}</span>
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
          <h2 className="text-sm font-semibold mb-2">Category Cost Distribution</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={cost.category_breakdown}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.3} />
                <XAxis dataKey="category" tick={{ fontSize: 10 }} />
                <YAxis tick={{ fontSize: 10 }} tickFormatter={(v) => `₹${(v / 100000).toFixed(1)}L`} />
                <Tooltip formatter={(val) => fmtCurrency(Number(val ?? 0))} />
                <Bar dataKey="total" name="Category Amount" fill="#2563eb" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden">
        <div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800 text-xs font-semibold">
          Cross-Project Cost Comparison
        </div>
        <table className="w-full text-left text-xs">
          <thead className="bg-slate-50 dark:bg-slate-800/80">
            <tr>
              <th className="px-4 py-2.5">Project</th>
              <th className="px-4 py-2.5">Code</th>
              <th className="px-4 py-2.5 text-right">Total Estimated Cost</th>
              <th className="px-4 py-2.5 text-right">Cost / m²</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
            {comparison.map((c) => (
              <tr key={c.project_id}>
                <td className="px-4 py-2.5 font-semibold">{c.project_name}</td>
                <td className="px-4 py-2.5 font-mono text-slate-500">{c.code}</td>
                <td className="px-4 py-2.5 text-right font-mono font-bold text-blue-600">{fmtCurrency(c.grand_total)}</td>
                <td className="px-4 py-2.5 text-right font-mono">{fmtCurrency(c.cost_per_sqm)}/m²</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
