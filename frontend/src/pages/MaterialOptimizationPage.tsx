import React, { useEffect, useState } from 'react';
import { Sparkles, ShieldAlert } from 'lucide-react';
import { api, fmtCurrency, fmtNum } from '../api/client';
import { MetricCard } from '../components/MetricCard';
import type { OptimizationItem } from '../types';

interface Props {
  projectId: number | null;
}

export const MaterialOptimizationPage: React.FC<Props> = ({ projectId }) => {
  const [items, setItems] = useState<OptimizationItem[]>([]);
  const [totalSavings, setTotalSavings] = useState(0);
  const [targetReduction, setTargetReduction] = useState(1.5);
  const [tileOpt, setTileOpt] = useState(true);
  const [stockNet, setStockNet] = useState(true);
  const [busy, setBusy] = useState(false);

  const load = async () => {
    if (!projectId) return;
    const res = await api.get<{ total_estimated_savings: number; items: OptimizationItem[] }>(`/api/projects/${projectId}/optimizations`);
    setItems(res.items);
    setTotalSavings(res.total_estimated_savings);
  };

  useEffect(() => {
    load();
  }, [projectId]);

  const runOpt = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!projectId) return;
    setBusy(true);
    const res = await api.post<{ total_estimated_savings: number; items: OptimizationItem[] }>(`/api/projects/${projectId}/optimizations/run`, {
      target_wastage_reduction_pct: targetReduction,
      include_tile_layout_opt: tileOpt,
      include_stock_netting: stockNet,
      include_rmc_batching: true,
    });
    setItems(res.items);
    setTotalSavings(res.total_estimated_savings);
    setBusy(false);
  };

  if (!projectId) return <div className="text-sm text-slate-500">Select a project first.</div>;

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-bold text-slate-900 dark:text-slate-50">Material Optimization</h1>
        <p className="text-xs text-slate-500 dark:text-slate-400">
          Identifies cutting waste, handling loss, and stock-reuse opportunities under strict engineering safety boundaries.
        </p>
      </div>

      <div className="p-3.5 rounded-xl bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-900/50 text-xs text-amber-800 dark:text-amber-300 flex items-start gap-2.5">
        <ShieldAlert className="w-4 h-4 shrink-0 mt-0.5" />
        <span>
          <b>Engineering Safety Policy:</b> BuildIQ never lowers concrete grades, member sizes, or structural steel ratios for cost reduction. All suggestions preserve specified structural design requirements and still require site/engineer approval.
        </span>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <form onSubmit={runOpt} className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-3 text-xs">
          <h2 className="text-sm font-semibold">Optimization Constraints</h2>
          <label className="block space-y-1">
            <span>Target Site Wastage Reduction (%)</span>
            <input type="number" step="0.5" min={0} max={5} value={targetReduction} onChange={(e) => setTargetReduction(Number(e.target.value))} className="w-full px-3 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 font-mono" />
          </label>
          <label className="flex items-center gap-2">
            <input type="checkbox" checked={tileOpt} onChange={(e) => setTileOpt(e.target.checked)} />
            <span>Include Tile Modular Layout Optimization</span>
          </label>
          <label className="flex items-center gap-2">
            <input type="checkbox" checked={stockNet} onChange={(e) => setStockNet(e.target.checked)} />
            <span>Include Existing Site Stock Netting</span>
          </label>
          <button type="submit" disabled={busy} className="w-full inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-white font-semibold cursor-pointer">
            <Sparkles className="w-3.5 h-3.5" /> {busy ? 'Analyzing...' : 'Run Optimization'}
          </button>
        </form>

        <div className="lg:col-span-2 grid grid-cols-1 sm:grid-cols-2 gap-4">
          <MetricCard title="Potential Material/Procurement Savings" value={fmtCurrency(totalSavings)} subtitle="Indicative savings across identified strategies" accent="emerald" />
          <MetricCard title="Actionable Recommendations" value={items.length} subtitle="Zero structural design compromise" accent="blue" />
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {items.map((opt) => (
          <div key={opt.id} className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-3">
            <div className="flex items-start justify-between gap-2">
              <h3 className="text-sm font-bold text-slate-900 dark:text-slate-100">{opt.title}</h3>
              <span className="px-2 py-0.5 rounded-full text-xs font-semibold bg-emerald-100 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300 shrink-0">
                Save {fmtCurrency(opt.estimated_cost_savings)} ({opt.improvement_pct}%)
              </span>
            </div>
            <div className="grid grid-cols-2 gap-2 text-xs">
              <div className="p-2.5 rounded-lg bg-slate-50 dark:bg-slate-800/60">
                <div className="text-[11px] text-slate-500">Current Requirement</div>
                <div className="font-mono font-semibold">{fmtNum(opt.current_requirement)} {opt.unit}</div>
              </div>
              <div className="p-2.5 rounded-lg bg-emerald-50/70 dark:bg-emerald-950/30">
                <div className="text-[11px] text-emerald-700 dark:text-emerald-400">Optimized Target</div>
                <div className="font-mono font-bold text-emerald-700 dark:text-emerald-300">{fmtNum(opt.optimized_requirement)} {opt.unit}</div>
              </div>
            </div>
            <div className="text-xs text-slate-600 dark:text-slate-300">
              <b>Trade-offs:</b> {opt.trade_offs}
            </div>
            <div className="text-[11px] text-slate-500">
              <b>Assumptions:</b> {opt.assumptions}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};
