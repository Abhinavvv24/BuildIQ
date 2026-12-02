import React, { useEffect, useState } from 'react';
import { X, HelpCircle, CheckCircle2, Info, Calendar, Layers } from 'lucide-react';
import { api } from '../api/client';
import type { CalculationTrace } from '../types';

interface WhyModalProps {
  traceId: number | null;
  onClose: () => void;
}

export const WhyModal: React.FC<WhyModalProps> = ({ traceId, onClose }) => {
  const [trace, setTrace] = useState<CalculationTrace | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!traceId) {
      setTrace(null);
      return;
    }
    setLoading(true);
    setError(null);
    api
      .get<CalculationTrace>(`/api/traces/${traceId}`)
      .then(setTrace)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [traceId]);

  if (!traceId) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 backdrop-blur-xs p-4">
      <div className="w-full max-w-2xl rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 shadow-2xl overflow-hidden flex flex-col max-h-[90vh]">
        <div className="flex items-center justify-between px-5 py-4 border-b border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900/80">
          <div className="flex items-center gap-2.5">
            <div className="p-1.5 rounded-lg bg-blue-600/10 text-blue-600 dark:text-blue-400">
              <HelpCircle className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                WHY? Calculation Traceability Ledger
              </h3>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Trace #{traceId} {trace ? `• ${trace.entity_type.toUpperCase()}` : ''}
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-500 hover:bg-slate-200/70 dark:hover:bg-slate-800 transition-colors"
            aria-label="Close trace modal"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="p-5 overflow-y-auto space-y-5">
          {loading && <div className="py-10 text-center text-sm text-slate-500">Loading calculation trace...</div>}
          {error && <div className="p-3 rounded-lg bg-red-50 dark:bg-red-950/40 text-red-700 dark:text-red-300 text-sm">{error}</div>}
          {trace && !loading && (
            <>
              <div className="flex flex-wrap items-center justify-between gap-3 p-4 rounded-lg bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700/70">
                <div>
                  <div className="text-xs uppercase tracking-wider text-slate-500 dark:text-slate-400 font-medium">
                    Calculated Output
                  </div>
                  <div className="text-base font-semibold text-slate-900 dark:text-slate-100 mt-0.5">{trace.title}</div>
                </div>
                <div className="text-right">
                  <div className="text-2xl font-bold font-mono text-blue-600 dark:text-blue-400">
                    {trace.final_result.toLocaleString('en-IN', { maximumFractionDigits: 4 })}{' '}
                    <span className="text-sm font-medium text-slate-600 dark:text-slate-300">{trace.unit}</span>
                  </div>
                  {trace.wastage_pct !== null && (
                    <div className="text-xs text-amber-600 dark:text-amber-400 font-medium">
                      Includes {trace.wastage_pct}% wastage allowance
                    </div>
                  )}
                </div>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div className="p-3.5 rounded-lg border border-slate-200 dark:border-slate-800">
                  <div className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-1.5">
                    Calculation Method
                  </div>
                  <div className="text-sm text-slate-800 dark:text-slate-200">{trace.calculation_method}</div>
                </div>
                <div className="p-3.5 rounded-lg border border-slate-200 dark:border-slate-800">
                  <div className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-1.5">Formula</div>
                  <code className="text-xs font-mono text-blue-700 dark:text-blue-300 break-all">{trace.formula}</code>
                </div>
              </div>

              <div>
                <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">
                  <Layers className="w-3.5 h-3.5" /> Original Inputs
                </div>
                <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
                  {Object.entries(trace.inputs || {}).map(([k, v]) => (
                    <div key={k} className="px-3 py-2 rounded-md bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-800">
                      <div className="text-[11px] text-slate-500 dark:text-slate-400">{k}</div>
                      <div className="text-xs font-mono font-semibold text-slate-900 dark:text-slate-100 truncate">
                        {typeof v === 'object' ? JSON.stringify(v) : String(v)}
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              <div>
                <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">
                  <CheckCircle2 className="w-3.5 h-3.5" /> Step-by-Step Derivation
                </div>
                <div className="border border-slate-200 dark:border-slate-800 rounded-lg overflow-hidden">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300">
                      <tr>
                        <th className="px-3 py-2 w-10">#</th>
                        <th className="px-3 py-2">Step</th>
                        <th className="px-3 py-2">Expression</th>
                        <th className="px-3 py-2 text-right">Result</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                      {trace.steps.map((s) => (
                        <tr key={s.order} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                          <td className="px-3 py-2 font-mono text-slate-400">{s.order}</td>
                          <td className="px-3 py-2 font-medium text-slate-800 dark:text-slate-200">{s.label}</td>
                          <td className="px-3 py-2 font-mono text-slate-600 dark:text-slate-400">{s.expression}</td>
                          <td className="px-3 py-2 text-right font-mono font-semibold text-slate-900 dark:text-slate-100">
                            {s.value.toLocaleString('en-IN', { maximumFractionDigits: 4 })} {s.unit}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              {Object.keys(trace.assumptions || {}).length > 0 && (
                <div>
                  <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">
                    <Info className="w-3.5 h-3.5" /> Active Assumptions
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {Object.entries(trace.assumptions).map(([k, v]) => (
                      <span
                        key={k}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md text-xs bg-amber-50 dark:bg-amber-950/30 text-amber-800 dark:text-amber-300 border border-amber-200 dark:border-amber-900/50"
                      >
                        <span className="font-medium">{k}:</span>
                        <span className="font-mono">{String(v)}</span>
                      </span>
                    ))}
                  </div>
                </div>
              )}

              <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-slate-200 dark:border-slate-800 text-xs text-slate-500 dark:text-slate-400">
                <span>Basis: {trace.reference_basis}</span>
                {trace.calculated_at && (
                  <span className="inline-flex items-center gap-1">
                    <Calendar className="w-3.5 h-3.5" /> {new Date(trace.calculated_at).toLocaleString()}
                  </span>
                )}
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
};
