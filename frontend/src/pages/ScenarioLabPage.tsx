import React, { useEffect, useState } from 'react';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from 'recharts';
import { Plus, Trash2 } from 'lucide-react';
import { api, fmtCurrency, fmtNum } from '../api/client';
import type { ScenarioItem } from '../types';

interface Props {
  projectId: number | null;
}

export const ScenarioLabPage: React.FC<Props> = ({ projectId }) => {
  const [scenarios, setScenarios] = useState<ScenarioItem[]>([]);
  const [selected, setSelected] = useState<ScenarioItem | null>(null);
  const [showForm, setShowForm] = useState(false);

  const [name, setName] = useState('');
  const [desc, setDesc] = useState('');
  const [paramType, setParamType] = useState('slab_thickness_mm');
  const [newValue, setNewValue] = useState('150');
  const [rateMult, setRateMult] = useState('0');
  const [busy, setBusy] = useState(false);

  const load = async () => {
    if (!projectId) return;
    const rows = await api.get<ScenarioItem[]>(`/api/projects/${projectId}/scenarios`);
    setScenarios(rows);
    if (rows.length > 0) setSelected(rows[0]);
    else setSelected(null);
  };

  useEffect(() => {
    load();
  }, [projectId]);

  const createScenario = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!projectId) return;
    setBusy(true);
    const changes: Array<{ parameter_type: string; target_scope: string; new_value: string }> = [
      { parameter_type: paramType, target_scope: 'all', new_value: newValue },
    ];
    if (Number(rateMult) !== 0) {
      changes.push({ parameter_type: 'rate_multiplier_pct', target_scope: 'all', new_value: rateMult });
    }
    try {
      const created = await api.post<ScenarioItem>(`/api/projects/${projectId}/scenarios`, {
        name,
        description: desc,
        changes,
      });
      setShowForm(false);
      setName('');
      setDesc('');
      await load();
      setSelected(created);
    } finally {
      setBusy(false);
    }
  };

  const removeScenario = async (id: number) => {
    await api.del(`/api/scenarios/${id}`);
    await load();
  };

  if (!projectId) return <div className="text-sm text-slate-500">Select a project first.</div>;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-slate-50">Scenario Lab (What-If Analysis)</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Test design, mix, thickness, wastage, tile, and rate variations non-destructively. Baseline project data always stays untouched.
          </p>
        </div>
        <button
          onClick={() => setShowForm(!showForm)}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-blue-600 hover:bg-blue-700 text-white cursor-pointer"
        >
          <Plus className="w-3.5 h-3.5" /> New Scenario
        </button>
      </div>

      {showForm && (
        <form onSubmit={createScenario} className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 space-y-3 text-xs">
          <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
            <label className="space-y-1">
              <span className="font-medium">Scenario Name *</span>
              <input required value={name} onChange={(e) => setName(e.target.value)} className="w-full px-2.5 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800" placeholder="e.g. M25 Grade Upgrade" />
            </label>
            <label className="space-y-1">
              <span className="font-medium">Primary Parameter</span>
              <select value={paramType} onChange={(e) => setParamType(e.target.value)} className="w-full px-2.5 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800">
                <option value="slab_thickness_mm">Slab Thickness (mm)</option>
                <option value="concrete_grade">Concrete Grade (M20/M25/M30)</option>
                <option value="masonry_thickness_mm">Masonry Thickness (mm)</option>
                <option value="tile_size_mm">Tile Size (mm)</option>
                <option value="wastage_pct">Material Wastage (%)</option>
                <option value="floor_area_pct">Floor Area Variation (%)</option>
              </select>
            </label>
            <label className="space-y-1">
              <span className="font-medium">New Value</span>
              <input required value={newValue} onChange={(e) => setNewValue(e.target.value)} className="w-full px-2.5 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 font-mono" />
            </label>
            <label className="space-y-1">
              <span className="font-medium">Rate Escalation / Discount (%)</span>
              <input type="number" step="0.5" value={rateMult} onChange={(e) => setRateMult(e.target.value)} className="w-full px-2.5 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 font-mono" />
            </label>
          </div>
          <label className="block space-y-1">
            <span className="font-medium">Notes / Description</span>
            <input value={desc} onChange={(e) => setDesc(e.target.value)} className="w-full px-2.5 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800" />
          </label>
          <div className="flex justify-end">
            <button type="submit" disabled={busy} className="px-4 py-2 rounded-lg bg-blue-600 text-white font-semibold cursor-pointer">
              {busy ? 'Simulating...' : 'Run & Save Scenario'}
            </button>
          </div>
        </form>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-4 space-y-2.5">
          {scenarios.map((s) => (
            <div
              key={s.id}
              onClick={() => setSelected(s)}
              className={`p-4 rounded-xl border cursor-pointer transition-colors ${
                selected?.id === s.id
                  ? 'border-blue-500 bg-blue-50/60 dark:bg-blue-950/30'
                  : 'border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900'
              }`}
            >
              <div className="flex items-start justify-between gap-2">
                <div className="text-sm font-semibold">{s.name}</div>
                <button
                  onClick={(e) => {
                    e.stopPropagation();
                    removeScenario(s.id);
                  }}
                  className="p-1 text-rose-500 hover:bg-rose-50 dark:hover:bg-rose-950/40 rounded"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              </div>
              <div className="text-xs text-slate-500 mt-1">{s.description}</div>
              <div className="mt-2 flex items-center justify-between text-xs font-mono">
                <span>{fmtCurrency(s.scenario_cost)}</span>
                <span className={s.cost_delta >= 0 ? 'text-rose-600 font-semibold' : 'text-emerald-600 font-semibold'}>
                  {s.cost_delta >= 0 ? '+' : ''}
                  {fmtCurrency(s.cost_delta)} ({s.cost_delta_pct >= 0 ? '+' : ''}{s.cost_delta_pct}%)
                </span>
              </div>
            </div>
          ))}
        </div>

        <div className="lg:col-span-8">
          {selected ? (
            <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="text-base font-bold">{selected.name}</h2>
                  <p className="text-xs text-slate-500">{selected.description}</p>
                </div>
                <div className="text-right font-mono">
                  <div className="text-xs text-slate-500">Baseline → Scenario</div>
                  <div className="text-sm font-bold">
                    {fmtCurrency(selected.baseline_cost)} → {fmtCurrency(selected.scenario_cost)}
                  </div>
                </div>
              </div>

              <div className="h-48">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={[
                      { name: 'Baseline', cost: selected.baseline_cost },
                      { name: selected.name, cost: selected.scenario_cost },
                    ]}
                  >
                    <CartesianGrid strokeDasharray="3 3" opacity={0.3} />
                    <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} tickFormatter={(v) => `₹${(v / 100000).toFixed(1)}L`} />
                    <Tooltip formatter={(val) => fmtCurrency(Number(val ?? 0))} />
                    <Bar dataKey="cost" fill="#2563eb" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                {Object.entries(selected.results?.quantity_deltas || {}).map(([k, delta]) => (
                  <div key={k} className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/50">
                    <div className="text-[11px] text-slate-500 uppercase">{k.replace(/_/g, ' ')}</div>
                    <div className={`font-mono font-bold mt-0.5 ${delta > 0 ? 'text-rose-600' : delta < 0 ? 'text-emerald-600' : ''}`}>
                      {delta > 0 ? '+' : ''}{fmtNum(delta, 2)}
                    </div>
                  </div>
                ))}
              </div>

              <div className="border border-slate-200 dark:border-slate-800 rounded-lg overflow-hidden">
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-50 dark:bg-slate-800/70">
                    <tr>
                      <th className="px-3 py-2">Material</th>
                      <th className="px-3 py-2 text-right">Baseline</th>
                      <th className="px-3 py-2 text-right">Scenario</th>
                      <th className="px-3 py-2 text-right">Delta</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                    {(selected.results?.material_comparisons || []).map((mc) => (
                      <tr key={mc.material_code}>
                        <td className="px-3 py-2 font-medium">{mc.material_name}</td>
                        <td className="px-3 py-2 text-right font-mono">{fmtNum(mc.baseline_qty)} {mc.unit}</td>
                        <td className="px-3 py-2 text-right font-mono">{fmtNum(mc.scenario_qty)} {mc.unit}</td>
                        <td className={`px-3 py-2 text-right font-mono font-semibold ${mc.delta_qty > 0 ? 'text-rose-600' : mc.delta_qty < 0 ? 'text-emerald-600' : ''}`}>
                          {mc.delta_qty > 0 ? '+' : ''}{fmtNum(mc.delta_qty)} ({mc.delta_pct > 0 ? '+' : ''}{mc.delta_pct}%)
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          ) : (
            <div className="p-8 text-center text-xs text-slate-500 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
              Create a scenario to inspect quantity, material, cost, and carbon differences.
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
