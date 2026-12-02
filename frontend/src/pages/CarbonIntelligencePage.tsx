import React, { useEffect, useState } from 'react';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from 'recharts';
import { Leaf, AlertTriangle, Save } from 'lucide-react';
import { api, fmtNum } from '../api/client';
import { MetricCard } from '../components/MetricCard';
import type { CarbonSummary } from '../types';

interface CarbonFactorRow {
  id: number;
  material_code: string;
  material_name: string;
  factor_kgco2e_per_unit: number;
  unit: string;
  source: string;
  publication_date: string;
  geographic_scope: string;
  assumptions: string;
}

interface Props {
  projectId: number | null;
}

export const CarbonIntelligencePage: React.FC<Props> = ({ projectId }) => {
  const [carbon, setCarbon] = useState<CarbonSummary | null>(null);
  const [factors, setFactors] = useState<CarbonFactorRow[]>([]);
  const [tab, setTab] = useState<'summary' | 'factors'>('summary');

  const load = async () => {
    if (!projectId) return;
    const [cRes, fRes] = await Promise.all([
      api.get<CarbonSummary>(`/api/projects/${projectId}/carbon`),
      api.get<CarbonFactorRow[]>('/api/carbon/factors'),
    ]);
    setCarbon(cRes);
    setFactors(fRes);
  };

  useEffect(() => {
    load();
  }, [projectId]);

  const saveFactor = async (id: number, val: number) => {
    await api.put(`/api/carbon/factors/${id}`, { factor_kgco2e_per_unit: val });
    await load();
  };

  if (!projectId) return <div className="text-sm text-slate-500">Select a project first.</div>;
  if (!carbon) return <div className="py-10 text-center text-sm text-slate-500">Computing preliminary embodied carbon...</div>;

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-bold text-slate-900 dark:text-slate-50">Carbon Intelligence</h1>
        <p className="text-xs text-slate-500 dark:text-slate-400">
          Preliminary material embodied-carbon estimation (kgCO₂e) with configurable cradle-to-gate emission factors.
        </p>
      </div>

      <div className="p-3.5 rounded-xl bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-900/50 text-xs text-amber-800 dark:text-amber-300 flex items-center gap-2">
        <AlertTriangle className="w-4 h-4 shrink-0" />
        <span>
          <b>{carbon.disclaimer}</b> Results depend on user-configurable indicative factors and exclude operational energy, site transport, and end-of-life stages.
        </span>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <MetricCard title="Preliminary Total Carbon" value={`${fmtNum(carbon.total_tonnes_co2e, 2)} tCO₂e`} subtitle={`${fmtNum(carbon.total_kgco2e, 0)} kgCO₂e`} icon={<Leaf className="w-5 h-5" />} accent="emerald" />
        <MetricCard title="Top Contributor" value={carbon.breakdown[0]?.material_name || '-'} subtitle={`${carbon.breakdown[0]?.share_pct || 0}% of total`} accent="amber" />
        <MetricCard title="Reduction Opportunities" value={carbon.reduction_opportunities.length} subtitle="Preliminary low-carbon pathways" accent="blue" />
      </div>

      <div className="flex gap-2 border-b border-slate-200 dark:border-slate-800">
        <button onClick={() => setTab('summary')} className={`px-3 py-2 text-xs font-medium border-b-2 cursor-pointer ${tab === 'summary' ? 'border-blue-600 text-blue-600' : 'border-transparent text-slate-500'}`}>
          Emissions Breakdown
        </button>
        <button onClick={() => setTab('factors')} className={`px-3 py-2 text-xs font-medium border-b-2 cursor-pointer ${tab === 'factors' ? 'border-blue-600 text-blue-600' : 'border-transparent text-slate-500'}`}>
          Configurable Emission Factors ({factors.length})
        </button>
      </div>

      {tab === 'summary' ? (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div className="lg:col-span-5 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
            <h2 className="text-sm font-semibold mb-3">Material Contribution (kgCO₂e)</h2>
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={carbon.breakdown.slice(0, 7)} layout="vertical">
                  <CartesianGrid strokeDasharray="3 3" opacity={0.3} />
                  <XAxis type="number" tick={{ fontSize: 10 }} />
                  <YAxis dataKey="material_code" type="category" width={110} tick={{ fontSize: 10 }} />
                  <Tooltip formatter={(val) => `${fmtNum(Number(val ?? 0), 1)} kgCO₂e`} />
                  <Bar dataKey="emissions_kgco2e" fill="#059669" radius={[0, 4, 4, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="lg:col-span-7 space-y-4">
            <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 dark:bg-slate-800/80">
                  <tr>
                    <th className="px-3 py-2.5">Material</th>
                    <th className="px-3 py-2.5 text-right">Qty</th>
                    <th className="px-3 py-2.5 text-right">Factor</th>
                    <th className="px-3 py-2.5 text-right">kgCO₂e</th>
                    <th className="px-3 py-2.5 text-right">Share</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                  {carbon.breakdown.map((row) => (
                    <tr key={row.material_code}>
                      <td className="px-3 py-2 font-medium">{row.material_name}</td>
                      <td className="px-3 py-2 text-right font-mono">{fmtNum(row.quantity)} {row.unit}</td>
                      <td className="px-3 py-2 text-right font-mono">{row.emission_factor}</td>
                      <td className="px-3 py-2 text-right font-mono font-bold text-emerald-700 dark:text-emerald-400">{fmtNum(row.emissions_kgco2e, 1)}</td>
                      <td className="px-3 py-2 text-right font-mono">{row.share_pct}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {carbon.reduction_opportunities.map((opp, idx) => (
              <div key={idx} className="p-4 rounded-xl border border-emerald-200 dark:border-emerald-900 bg-emerald-50/50 dark:bg-emerald-950/20 text-xs">
                <div className="font-bold text-emerald-900 dark:text-emerald-200 flex justify-between">
                  <span>{opp.title}</span>
                  <span className="font-mono">~{fmtNum(opp.potential_reduction_kgco2e, 0)} kgCO₂e potential</span>
                </div>
                <p className="text-slate-600 dark:text-slate-300 mt-1">{opp.notes}</p>
              </div>
            ))}
          </div>
        </div>
      ) : (
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 dark:bg-slate-800/80">
              <tr>
                <th className="px-4 py-2.5">Material</th>
                <th className="px-4 py-2.5">Source &amp; Assumptions</th>
                <th className="px-4 py-2.5">Scope / Date</th>
                <th className="px-4 py-2.5 text-right">Factor (kgCO₂e / unit)</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {factors.map((f) => (
                <CarbonFactorRowItem key={f.id} factor={f} onSave={saveFactor} />
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};

const CarbonFactorRowItem: React.FC<{ factor: CarbonFactorRow; onSave: (id: number, val: number) => void }> = ({ factor, onSave }) => {
  const [val, setVal] = useState(factor.factor_kgco2e_per_unit);
  return (
    <tr>
      <td className="px-4 py-2.5 font-semibold">{factor.material_name} ({factor.unit})</td>
      <td className="px-4 py-2.5 text-slate-600 dark:text-slate-300">
        <div>{factor.source}</div>
        <div className="text-[11px] text-slate-400">{factor.assumptions}</div>
      </td>
      <td className="px-4 py-2.5 text-[11px] text-slate-500">{factor.geographic_scope} • {factor.publication_date}</td>
      <td className="px-4 py-2.5 text-right">
        <div className="inline-flex items-center gap-1">
          <input type="number" step="0.01" value={val} onChange={(e) => setVal(Number(e.target.value))} className="w-20 px-2 py-1 text-right font-mono rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800" />
          <button onClick={() => onSave(factor.id, val)} className="p-1.5 rounded bg-slate-100 dark:bg-slate-800 hover:bg-blue-600 hover:text-white cursor-pointer" title="Save factor">
            <Save className="w-3.5 h-3.5" />
          </button>
        </div>
      </td>
    </tr>
  );
};
