import React, { useEffect, useState } from 'react';
import { RefreshCw, Info, Save } from 'lucide-react';
import { api, fmtNum } from '../api/client';
import { WhyButton } from '../components/WhyButton';
import type { AssumptionItem, MaterialLine, MaterialSummaryItem, WastageItem } from '../types';

interface Props {
  projectId: number | null;
  onOpenTrace: (traceId: number) => void;
  onProjectChanged: () => void;
}

export const MaterialCalculatorPage: React.FC<Props> = ({ projectId, onOpenTrace, onProjectChanged }) => {
  const [summary, setSummary] = useState<MaterialSummaryItem[]>([]);
  const [lines, setLines] = useState<MaterialLine[]>([]);
  const [assumptions, setAssumptions] = useState<AssumptionItem[]>([]);
  const [wastage, setWastage] = useState<WastageItem[]>([]);
  const [tab, setTab] = useState<'summary' | 'lines' | 'assumptions'>('summary');
  const [busy, setBusy] = useState(false);

  const load = async () => {
    if (!projectId) return;
    setBusy(true);
    try {
      const [matRes, assRes, wasRes] = await Promise.all([
        api.get<{ summary: MaterialSummaryItem[]; lines: MaterialLine[] }>(`/api/projects/${projectId}/materials`),
        api.get<AssumptionItem[]>(`/api/assumptions?project_id=${projectId}`),
        api.get<WastageItem[]>(`/api/wastage?project_id=${projectId}`),
      ]);
      setSummary(matRes.summary);
      setLines(matRes.lines);
      setAssumptions(assRes);
      setWastage(wasRes);
    } finally {
      setBusy(false);
    }
  };

  useEffect(() => {
    load();
  }, [projectId]);

  const recalc = async () => {
    if (!projectId) return;
    setBusy(true);
    await api.post(`/api/projects/${projectId}/materials/recalculate`);
    await load();
    onProjectChanged();
  };

  const updateAssumption = async (key: string, val: string) => {
    if (!projectId) return;
    const num = Number(val);
    await api.put('/api/assumptions', {
      project_id: projectId,
      key,
      value: val,
      numeric_value: Number.isNaN(num) ? null : num,
    });
    await load();
    onProjectChanged();
  };

  const updateWastage = async (materialCode: string, pct: number) => {
    if (!projectId) return;
    await api.put('/api/wastage', {
      project_id: projectId,
      material_code: materialCode,
      wastage_pct: pct,
    });
    await load();
    onProjectChanged();
  };

  if (!projectId) return <div className="text-sm text-slate-500">Select a project first.</div>;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-slate-50">Material Calculation Engine</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Base Quantity → Material Conversion → Wastage Allowance → Final Requirement. Every assumption is configurable and clearly labeled.
          </p>
        </div>
        <button
          onClick={recalc}
          disabled={busy}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-blue-600 hover:bg-blue-700 text-white cursor-pointer"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${busy ? 'animate-spin' : ''}`} /> Recalculate Materials
        </button>
      </div>

      <div className="p-3 rounded-lg bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-900/50 text-xs text-amber-800 dark:text-amber-300 flex items-center gap-2">
        <Info className="w-4 h-4 shrink-0" />
        <span>
          Indicative Assumptions Notice: Volumetric mix ratios, dry volume factors (e.g. 1.54), mortar factors (1.33), and site wastage rates are indicative estimation parameters — adjust them for your project specifications.
        </span>
      </div>

      <div className="flex gap-2 border-b border-slate-200 dark:border-slate-800">
        {[
          { id: 'summary', label: `Material Summary (${summary.length})` },
          { id: 'lines', label: `Detailed Breakdown (${lines.length})` },
          { id: 'assumptions', label: 'Assumptions & Wastage Overrides' },
        ].map((t) => (
          <button
            key={t.id}
            onClick={() => setTab(t.id as typeof tab)}
            className={`px-3 py-2 text-xs font-medium border-b-2 transition-colors cursor-pointer ${
              tab === t.id
                ? 'border-blue-600 text-blue-600 dark:text-blue-400'
                : 'border-transparent text-slate-500 hover:text-slate-900 dark:hover:text-slate-200'
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {tab === 'summary' && (
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 dark:bg-slate-800/80 text-slate-600 dark:text-slate-300 border-b border-slate-200 dark:border-slate-800">
              <tr>
                <th className="px-4 py-3">Material</th>
                <th className="px-4 py-3 text-right">Base Requirement</th>
                <th className="px-4 py-3 text-right">Wastage %</th>
                <th className="px-4 py-3 text-right">Wastage Qty</th>
                <th className="px-4 py-3 text-right">Final Requirement</th>
                <th className="px-4 py-3 text-center">Unit</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {summary.map((m) => (
                <tr key={m.material_code} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                  <td className="px-4 py-3 font-semibold text-slate-900 dark:text-slate-100">
                    {m.material_name}
                    <div className="text-[11px] font-mono text-slate-400">{m.material_code} • {m.line_count} source item(s)</div>
                  </td>
                  <td className="px-4 py-3 text-right font-mono">{fmtNum(m.base_quantity, 2)}</td>
                  <td className="px-4 py-3 text-right font-mono text-amber-600">{m.effective_wastage_pct}%</td>
                  <td className="px-4 py-3 text-right font-mono text-amber-600">+{fmtNum(m.wastage_quantity, 2)}</td>
                  <td className="px-4 py-3 text-right font-mono font-bold text-blue-600 dark:text-blue-400">
                    {fmtNum(m.final_quantity, 2)}
                  </td>
                  <td className="px-4 py-3 text-center font-mono text-slate-500">{m.unit}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {tab === 'lines' && (
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 dark:bg-slate-800/80 text-slate-600 dark:text-slate-300 border-b border-slate-200 dark:border-slate-800">
                <tr>
                  <th className="px-4 py-2.5">Material</th>
                  <th className="px-4 py-2.5">Source Element / Activity</th>
                  <th className="px-4 py-2.5 text-right">Base Qty</th>
                  <th className="px-4 py-2.5 text-right">Wastage</th>
                  <th className="px-4 py-2.5 text-right">Final Qty</th>
                  <th className="px-4 py-2.5 text-right">Trace</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                {lines.map((ln) => (
                  <tr key={ln.id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                    <td className="px-4 py-2.5 font-semibold">{ln.material_name}</td>
                    <td className="px-4 py-2.5 text-slate-600 dark:text-slate-300">{ln.source_activity}</td>
                    <td className="px-4 py-2.5 text-right font-mono">{fmtNum(ln.base_quantity, 3)}</td>
                    <td className="px-4 py-2.5 text-right font-mono text-amber-600">
                      {ln.wastage_pct}% (+{fmtNum(ln.wastage_quantity, 3)})
                    </td>
                    <td className="px-4 py-2.5 text-right font-mono font-bold">
                      {fmtNum(ln.final_quantity, 3)} {ln.unit}
                    </td>
                    <td className="px-4 py-2.5 text-right">
                      <WhyButton traceId={ln.trace_id} onOpen={onOpenTrace} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === 'assumptions' && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 space-y-3">
            <h2 className="text-sm font-semibold">Conversion &amp; Mix Assumptions (Project Override)</h2>
            <div className="divide-y divide-slate-200 dark:divide-slate-800 max-h-[500px] overflow-y-auto">
              {assumptions.map((a) => (
                <AssumptionRow key={a.key} item={a} onSave={updateAssumption} />
              ))}
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 space-y-3">
            <h2 className="text-sm font-semibold">Material Wastage Percentages (Project Override)</h2>
            <div className="divide-y divide-slate-200 dark:divide-slate-800 max-h-[500px] overflow-y-auto">
              {wastage.map((w) => (
                <WastageRow key={w.material_code} item={w} onSave={updateWastage} />
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

const AssumptionRow: React.FC<{ item: AssumptionItem; onSave: (k: string, v: string) => void }> = ({ item, onSave }) => {
  const [val, setVal] = useState(item.value);
  useEffect(() => setVal(item.value), [item.value]);
  return (
    <div className="py-2.5 flex items-center justify-between gap-3 text-xs">
      <div className="min-w-0">
        <div className="font-medium text-slate-900 dark:text-slate-100 flex items-center gap-1.5">
          {item.label}
          <span className={`px-1.5 py-0.5 rounded text-[10px] ${item.is_project_override ? 'bg-blue-100 text-blue-700 dark:bg-blue-950 dark:text-blue-300' : 'bg-slate-100 text-slate-500 dark:bg-slate-800'}`}>
            {item.is_project_override ? 'Override' : 'Indicative Default'}
          </span>
        </div>
        <div className="text-[11px] text-slate-500">{item.description}</div>
      </div>
      <div className="flex items-center gap-1.5 shrink-0">
        <input
          value={val}
          onChange={(e) => setVal(e.target.value)}
          className="w-24 px-2 py-1 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 font-mono text-right"
        />
        <span className="text-[11px] text-slate-400 w-10">{item.unit}</span>
        <button
          onClick={() => onSave(item.key, val)}
          className="p-1.5 rounded bg-slate-100 dark:bg-slate-800 hover:bg-blue-600 hover:text-white cursor-pointer"
          title="Save override"
        >
          <Save className="w-3.5 h-3.5" />
        </button>
      </div>
    </div>
  );
};

const WastageRow: React.FC<{ item: WastageItem; onSave: (code: string, pct: number) => void }> = ({ item, onSave }) => {
  const [pct, setPct] = useState(item.wastage_pct);
  useEffect(() => setPct(item.wastage_pct), [item.wastage_pct]);
  return (
    <div className="py-2.5 flex items-center justify-between gap-3 text-xs">
      <div>
        <div className="font-medium text-slate-900 dark:text-slate-100 flex items-center gap-1.5">
          {item.material_name}
          <span className={`px-1.5 py-0.5 rounded text-[10px] ${item.is_project_override ? 'bg-blue-100 text-blue-700 dark:bg-blue-950 dark:text-blue-300' : 'bg-slate-100 text-slate-500 dark:bg-slate-800'}`}>
            {item.is_project_override ? 'Override' : 'Indicative'}
          </span>
        </div>
        <div className="text-[11px] text-slate-500">{item.rationale}</div>
      </div>
      <div className="flex items-center gap-1.5 shrink-0">
        <input
          type="number"
          step="0.5"
          min={0}
          max={50}
          value={pct}
          onChange={(e) => setPct(Number(e.target.value))}
          className="w-20 px-2 py-1 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 font-mono text-right"
        />
        <span className="text-[11px] text-slate-400">%</span>
        <button
          onClick={() => onSave(item.material_code, pct)}
          className="p-1.5 rounded bg-slate-100 dark:bg-slate-800 hover:bg-blue-600 hover:text-white cursor-pointer"
          title="Save wastage override"
        >
          <Save className="w-3.5 h-3.5" />
        </button>
      </div>
    </div>
  );
};
