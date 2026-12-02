import React, { useEffect, useState } from 'react';
import { RefreshCw, Calculator } from 'lucide-react';
import { api, fmtNum } from '../api/client';
import { WhyButton } from '../components/WhyButton';
import type { QuantityItem } from '../types';

interface Props {
  projectId: number | null;
  onOpenTrace: (traceId: number) => void;
  onProjectChanged: () => void;
}

export const QuantityCalculatorPage: React.FC<Props> = ({ projectId, onOpenTrace, onProjectChanged }) => {
  const [summary, setSummary] = useState<Array<{ activity_type: string; unit: string; total_net_quantity: number; count: number }>>([]);
  const [items, setItems] = useState<QuantityItem[]>([]);
  const [filterAct, setFilterAct] = useState('all');
  const [loading, setLoading] = useState(false);

  const load = async () => {
    if (!projectId) return;
    setLoading(true);
    try {
      const res = await api.get<{ summary: typeof summary; items: QuantityItem[] }>(`/api/projects/${projectId}/quantities`);
      setSummary(res.summary);
      setItems(res.items);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [projectId]);

  const recalc = async () => {
    if (!projectId) return;
    setLoading(true);
    await api.post(`/api/projects/${projectId}/quantities/recalculate`);
    await load();
    onProjectChanged();
  };

  if (!projectId) return <div className="text-sm text-slate-500">Select a project first.</div>;

  const filtered = filterAct === 'all' ? items : items.filter((i) => i.activity_type === filterAct);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-slate-50">Quantity Calculator</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Activity-wise geometric quantity takeoff ledger with gross, deductions, net quantities, and full WHY? traces.
          </p>
        </div>
        <button
          onClick={recalc}
          disabled={loading}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-blue-600 hover:bg-blue-700 text-white cursor-pointer"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} /> Recalculate Quantities
        </button>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3">
        {summary.map((s) => (
          <button
            key={s.activity_type}
            onClick={() => setFilterAct(filterAct === s.activity_type ? 'all' : s.activity_type)}
            className={`text-left p-3.5 rounded-xl border transition-colors cursor-pointer ${
              filterAct === s.activity_type
                ? 'border-blue-500 bg-blue-50/70 dark:bg-blue-950/40'
                : 'border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900'
            }`}
          >
            <div className="text-[11px] uppercase tracking-wider font-semibold text-slate-500">{s.activity_type}</div>
            <div className="mt-1 text-lg font-bold font-mono text-slate-900 dark:text-slate-100">
              {fmtNum(s.total_net_quantity, 2)} <span className="text-xs font-normal text-slate-500">{s.unit}</span>
            </div>
            <div className="text-[11px] text-slate-400 mt-0.5">{s.count} calculation(s)</div>
          </button>
        ))}
      </div>

      <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden">
        <div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
          <div className="text-xs font-semibold flex items-center gap-2">
            <Calculator className="w-4 h-4 text-blue-600" /> Detailed Quantity Calculations ({filtered.length})
          </div>
          {filterAct !== 'all' && (
            <button onClick={() => setFilterAct('all')} className="text-xs text-blue-600 hover:underline cursor-pointer">
              Show all activities
            </button>
          )}
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 dark:bg-slate-800/80 text-slate-600 dark:text-slate-300 border-b border-slate-200 dark:border-slate-800">
              <tr>
                <th className="px-4 py-2.5">Activity</th>
                <th className="px-4 py-2.5">Description</th>
                <th className="px-4 py-2.5 text-right">Gross</th>
                <th className="px-4 py-2.5 text-right">Deductions</th>
                <th className="px-4 py-2.5 text-right">Net Qty</th>
                <th className="px-4 py-2.5">Formula Used</th>
                <th className="px-4 py-2.5 text-right">Trace</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {filtered.map((q) => (
                <tr key={q.id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                  <td className="px-4 py-2.5 uppercase font-semibold text-[11px] text-slate-500">{q.activity_type}</td>
                  <td className="px-4 py-2.5 font-medium text-slate-900 dark:text-slate-100">{q.description}</td>
                  <td className="px-4 py-2.5 text-right font-mono">{fmtNum(q.gross_quantity, 3)}</td>
                  <td className="px-4 py-2.5 text-right font-mono text-amber-600">-{fmtNum(q.deduction_quantity, 3)}</td>
                  <td className="px-4 py-2.5 text-right font-mono font-bold text-blue-600 dark:text-blue-400">
                    {fmtNum(q.net_quantity, 3)} {q.unit}
                  </td>
                  <td className="px-4 py-2.5 font-mono text-[11px] text-slate-500 max-w-xs truncate">{q.formula_used}</td>
                  <td className="px-4 py-2.5 text-right">
                    <WhyButton traceId={q.trace_id} onOpen={onOpenTrace} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
