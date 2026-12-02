import React, { useEffect, useState } from 'react';
import { History, Plus, Save, Info } from 'lucide-react';
import { api, fmtCurrency } from '../api/client';
import type { RateRecord } from '../types';

interface Props {
  projectId: number | null;
  onProjectChanged: () => void;
}

export const RateAnalysisPage: React.FC<Props> = ({ projectId, onProjectChanged }) => {
  const [rates, setRates] = useState<RateRecord[]>([]);
  const [selected, setSelected] = useState<RateRecord | null>(null);
  const [history, setHistory] = useState<Array<{ id: number; previous_total_rate: number; new_total_rate: number; reason: string; changed_at: string }>>([]);
  const [rateSource, setRateSource] = useState('user_entered');
  const [matCost, setMatCost] = useState(0);
  const [labCost, setLabCost] = useState(0);
  const [eqCost, setEqCost] = useState(0);
  const [othCost, setOthCost] = useState(0);
  const [reason, setReason] = useState('Updated local market rate');
  const [showNew, setShowNew] = useState(false);
  const [newForm, setNewForm] = useState({ item_code: '', item_name: '', category: 'Other', unit: 'm3', material_cost: 0, labour_cost: 0, equipment_cost: 0, other_cost: 0 });

  const load = async () => {
    const rows = await api.get<RateRecord[]>(projectId ? `/api/rates?project_id=${projectId}` : '/api/rates');
    setRates(rows);
    if (rows.length > 0 && (!selected || !rows.some((r) => r.id === selected.id))) {
      selectRate(rows[0]);
    } else if (selected) {
      const updated = rows.find((r) => r.item_code === selected.item_code);
      if (updated) selectRate(updated);
    }
  };

  const selectRate = async (r: RateRecord) => {
    setSelected(r);
    setRateSource(r.rate_source);
    setMatCost(r.material_cost);
    setLabCost(r.labour_cost);
    setEqCost(r.equipment_cost);
    setOthCost(r.other_cost);
    const hist = await api.get<typeof history>(`/api/rates/${r.id}/history`);
    setHistory(hist);
  };

  useEffect(() => {
    load();
  }, [projectId]);

  const handleOverrideAndSave = async () => {
    if (!selected) return;
    let targetId = selected.id;
    if (projectId && !selected.is_project_override) {
      const ov = await api.post<RateRecord>(`/api/rates/${selected.id}/override?project_id=${projectId}`);
      targetId = ov.id;
    }
    await api.put(`/api/rates/${targetId}`, {
      material_cost: matCost,
      labour_cost: labCost,
      equipment_cost: eqCost,
      other_cost: othCost,
      rate_source: rateSource,
      reason,
      analysis_lines: [],
    });
    await load();
    onProjectChanged();
  };

  const createNewRate = async (e: React.FormEvent) => {
    e.preventDefault();
    await api.post('/api/rates', { ...newForm, project_id: projectId, rate_source: 'user_entered' });
    setShowNew(false);
    setNewForm({ item_code: '', item_name: '', category: 'Other', unit: 'm3', material_cost: 0, labour_cost: 0, equipment_cost: 0, other_cost: 0 });
    await load();
    onProjectChanged();
  };

  const SOURCE_BADGE: Record<string, string> = {
    indicative_sample: 'bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300',
    user_entered: 'bg-blue-100 text-blue-800 dark:bg-blue-950/60 dark:text-blue-300',
    verified_external: 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300',
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-slate-50">Rate Database &amp; Rate Analysis</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Composite Material + Labour + Equipment + Other rate breakdowns. Prevents double-counting across BOQ and Cost Estimation.
          </p>
        </div>
        <button
          onClick={() => setShowNew(!showNew)}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-blue-600 hover:bg-blue-700 text-white cursor-pointer"
        >
          <Plus className="w-3.5 h-3.5" /> Add Rate Item
        </button>
      </div>

      <div className="p-3 rounded-lg bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-900/50 text-xs text-amber-800 dark:text-amber-300 flex items-center gap-2">
        <Info className="w-4 h-4 shrink-0" />
        <span>
          Sample Rates Disclaimer: Rates tagged <b>indicative_sample</b> are illustrative baseline figures, not live local market rates. Override them with verified contractor quotes or DSR schedules.
        </span>
      </div>

      {showNew && (
        <form onSubmit={createNewRate} className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 grid grid-cols-2 md:grid-cols-6 gap-3 text-xs items-end">
          <label className="space-y-1"><span className="font-medium">Code *</span><input required value={newForm.item_code} onChange={(e) => setNewForm({ ...newForm, item_code: e.target.value })} className="w-full px-2 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800" placeholder="CON-M30" /></label>
          <label className="space-y-1 col-span-2"><span className="font-medium">Item Name *</span><input required value={newForm.item_name} onChange={(e) => setNewForm({ ...newForm, item_name: e.target.value })} className="w-full px-2 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800" /></label>
          <label className="space-y-1"><span className="font-medium">Unit</span><input value={newForm.unit} onChange={(e) => setNewForm({ ...newForm, unit: e.target.value })} className="w-full px-2 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800" /></label>
          <label className="space-y-1"><span className="font-medium">Material Cost</span><input type="number" value={newForm.material_cost} onChange={(e) => setNewForm({ ...newForm, material_cost: Number(e.target.value) })} className="w-full px-2 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800" /></label>
          <button type="submit" className="px-3 py-2 rounded-lg bg-blue-600 text-white font-semibold cursor-pointer">Save Rate</button>
        </form>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-6 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden">
          <div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800 text-xs font-semibold">
            Rate Schedule ({rates.length} items)
          </div>
          <div className="divide-y divide-slate-200 dark:divide-slate-800 max-h-[600px] overflow-y-auto">
            {rates.map((r) => (
              <button
                key={r.id}
                onClick={() => selectRate(r)}
                className={`w-full text-left px-4 py-3 flex items-center justify-between gap-2 transition-colors cursor-pointer ${
                  selected?.id === r.id ? 'bg-blue-50 dark:bg-blue-950/40' : 'hover:bg-slate-50 dark:hover:bg-slate-800/40'
                }`}
              >
                <div className="min-w-0">
                  <div className="text-xs font-semibold text-slate-900 dark:text-slate-100 flex items-center gap-2">
                    <span className="font-mono text-blue-600 dark:text-blue-400">{r.item_code}</span>
                    <span className="truncate">{r.item_name}</span>
                  </div>
                  <div className="mt-1 flex items-center gap-1.5">
                    <span className={`px-1.5 py-0.5 rounded text-[10px] font-medium ${SOURCE_BADGE[r.rate_source] || 'bg-slate-100'}`}>
                      {r.rate_source}
                    </span>
                    {r.is_project_override && (
                      <span className="px-1.5 py-0.5 rounded text-[10px] bg-purple-100 text-purple-700 dark:bg-purple-950 dark:text-purple-300">
                        Project Override
                      </span>
                    )}
                  </div>
                </div>
                <div className="text-right shrink-0">
                  <div className="text-xs font-bold font-mono">{fmtCurrency(r.total_rate)}</div>
                  <div className="text-[11px] text-slate-500">per {r.unit}</div>
                </div>
              </button>
            ))}
          </div>
        </div>

        <div className="lg:col-span-6 space-y-5">
          {selected && (
            <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-4">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="text-xs font-mono text-blue-600">{selected.item_code} • {selected.category}</div>
                  <h2 className="text-base font-bold text-slate-900 dark:text-slate-100">{selected.item_name}</h2>
                  <p className="text-xs text-slate-500 mt-0.5">{selected.description}</p>
                </div>
                <div className="text-right">
                  <div className="text-lg font-bold font-mono text-blue-600 dark:text-blue-400">
                    {fmtCurrency(matCost + labCost + eqCost + othCost)}
                  </div>
                  <div className="text-[11px] text-slate-500">per {selected.unit}</div>
                </div>
              </div>

              {selected.analysis_lines.length > 0 && (
                <div>
                  <div className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">
                    Detailed Rate Analysis Components
                  </div>
                  <div className="border border-slate-200 dark:border-slate-800 rounded-lg overflow-hidden">
                    <table className="w-full text-left text-xs">
                      <thead className="bg-slate-50 dark:bg-slate-800/70">
                        <tr>
                          <th className="px-3 py-2">Type</th>
                          <th className="px-3 py-2">Resource</th>
                          <th className="px-3 py-2 text-right">Coeff</th>
                          <th className="px-3 py-2 text-right">Unit Rate</th>
                          <th className="px-3 py-2 text-right">Amount</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                        {selected.analysis_lines.map((ln) => (
                          <tr key={ln.id}>
                            <td className="px-3 py-2 uppercase text-[10px] font-semibold text-slate-500">{ln.component_type}</td>
                            <td className="px-3 py-2">{ln.component_name}</td>
                            <td className="px-3 py-2 text-right font-mono">{ln.coefficient} {ln.unit}</td>
                            <td className="px-3 py-2 text-right font-mono">{fmtCurrency(ln.unit_rate)}</td>
                            <td className="px-3 py-2 text-right font-mono font-semibold">{fmtCurrency(ln.amount)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}

              <div className="pt-3 border-t border-slate-200 dark:border-slate-800 space-y-3 text-xs">
                <div className="font-semibold text-slate-800 dark:text-slate-200">
                  Update / Override Rate {projectId ? 'for Active Project' : '(Global)'}
                </div>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                  <label className="space-y-1"><span>Material</span><input type="number" step="0.01" value={matCost} onChange={(e) => setMatCost(Number(e.target.value))} className="w-full px-2 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 font-mono" /></label>
                  <label className="space-y-1"><span>Labour</span><input type="number" step="0.01" value={labCost} onChange={(e) => setLabCost(Number(e.target.value))} className="w-full px-2 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 font-mono" /></label>
                  <label className="space-y-1"><span>Equipment</span><input type="number" step="0.01" value={eqCost} onChange={(e) => setEqCost(Number(e.target.value))} className="w-full px-2 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 font-mono" /></label>
                  <label className="space-y-1"><span>Other</span><input type="number" step="0.01" value={othCost} onChange={(e) => setOthCost(Number(e.target.value))} className="w-full px-2 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 font-mono" /></label>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                  <select value={rateSource} onChange={(e) => setRateSource(e.target.value)} className="px-2.5 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800">
                    <option value="indicative_sample">Indicative Sample</option>
                    <option value="user_entered">User Entered</option>
                    <option value="verified_external">Verified External / DSR</option>
                  </select>
                  <input value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Update reason" className="px-2.5 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800" />
                </div>
                <button
                  onClick={handleOverrideAndSave}
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-white font-semibold cursor-pointer"
                >
                  <Save className="w-3.5 h-3.5" /> Save Rate &amp; Refresh BOQ
                </button>
              </div>

              {history.length > 0 && (
                <div className="pt-3 border-t border-slate-200 dark:border-slate-800">
                  <div className="text-xs font-semibold flex items-center gap-1.5 text-slate-500 mb-2">
                    <History className="w-3.5 h-3.5" /> Rate History
                  </div>
                  <div className="space-y-1 text-[11px]">
                    {history.map((h) => (
                      <div key={h.id} className="flex justify-between text-slate-600 dark:text-slate-400">
                        <span>{h.reason}</span>
                        <span className="font-mono">
                          {fmtCurrency(h.previous_total_rate)} → {fmtCurrency(h.new_total_rate)}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
