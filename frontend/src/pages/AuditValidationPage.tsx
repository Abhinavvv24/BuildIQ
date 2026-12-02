import React, { useEffect, useState } from 'react';
import { ShieldCheck, AlertOctagon, AlertTriangle, Info, CheckCircle2, RefreshCw } from 'lucide-react';
import { api } from '../api/client';
import { MetricCard } from '../components/MetricCard';
import type { ValidationIssue } from '../types';

interface Props {
  projectId: number | null;
}

export const AuditValidationPage: React.FC<Props> = ({ projectId }) => {
  const [score, setScore] = useState(100);
  const [summary, setSummary] = useState({ errors: 0, warnings: 0, info: 0, total: 0 });
  const [issues, setIssues] = useState<ValidationIssue[]>([]);
  const [logs, setLogs] = useState<Array<{ id: number; action: string; entity_type: string; summary: string; created_at: string }>>([]);
  const [tab, setTab] = useState<'issues' | 'logs'>('issues');
  const [busy, setBusy] = useState(false);

  const load = async () => {
    if (!projectId) return;
    setBusy(true);
    try {
      const [valRes, logRes] = await Promise.all([
        api.get<{ data_quality_score: number; summary: typeof summary; issues: ValidationIssue[] }>(`/api/projects/${projectId}/validation`),
        api.get<typeof logs>(`/api/projects/${projectId}/audit-logs`),
      ]);
      setScore(valRes.data_quality_score);
      setSummary(valRes.summary);
      setIssues(valRes.issues);
      setLogs(logRes);
    } finally {
      setBusy(false);
    }
  };

  useEffect(() => {
    load();
  }, [projectId]);

  const runAudit = async () => {
    if (!projectId) return;
    setBusy(true);
    const res = await api.post<{ data_quality_score: number; summary: typeof summary; issues: ValidationIssue[] }>(
      `/api/projects/${projectId}/validation/run`
    );
    setScore(res.data_quality_score);
    setSummary(res.summary);
    setIssues(res.issues);
    setBusy(false);
  };

  const toggleResolve = async (id: number) => {
    await api.post(`/api/validation/issues/${id}/resolve`);
    await load();
  };

  if (!projectId) return <div className="text-sm text-slate-500">Select a project first.</div>;

  const SEV_STYLE: Record<string, string> = {
    error: 'border-rose-300 bg-rose-50/70 dark:border-rose-900 dark:bg-rose-950/30',
    warning: 'border-amber-300 bg-amber-50/70 dark:border-amber-900 dark:bg-amber-950/30',
    info: 'border-blue-200 bg-blue-50/70 dark:border-blue-900 dark:bg-blue-950/30',
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-slate-50">Audit &amp; Engineering Validation</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Detects missing dimensions, duplicates, anomalous consumption, missing rates, and BOQ inconsistencies without altering your calculations automatically.
          </p>
        </div>
        <button
          onClick={runAudit}
          disabled={busy}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-blue-600 hover:bg-blue-700 text-white cursor-pointer"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${busy ? 'animate-spin' : ''}`} /> Run Validation Scan
        </button>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <MetricCard title="Data Quality Score" value={`${score}/100`} icon={<ShieldCheck className="w-5 h-5" />} accent={score >= 85 ? 'emerald' : score >= 60 ? 'amber' : 'rose'} />
        <MetricCard title="Errors" value={summary.errors} icon={<AlertOctagon className="w-5 h-5" />} accent={summary.errors > 0 ? 'rose' : 'emerald'} />
        <MetricCard title="Warnings" value={summary.warnings} icon={<AlertTriangle className="w-5 h-5" />} accent={summary.warnings > 0 ? 'amber' : 'emerald'} />
        <MetricCard title="Advisory Notes" value={summary.info} icon={<Info className="w-5 h-5" />} accent="blue" />
      </div>

      <div className="flex gap-2 border-b border-slate-200 dark:border-slate-800">
        <button onClick={() => setTab('issues')} className={`px-3 py-2 text-xs font-medium border-b-2 cursor-pointer ${tab === 'issues' ? 'border-blue-600 text-blue-600' : 'border-transparent text-slate-500'}`}>
          Validation Findings ({issues.length})
        </button>
        <button onClick={() => setTab('logs')} className={`px-3 py-2 text-xs font-medium border-b-2 cursor-pointer ${tab === 'logs' ? 'border-blue-600 text-blue-600' : 'border-transparent text-slate-500'}`}>
          Audit Trail ({logs.length})
        </button>
      </div>

      {tab === 'issues' ? (
        <div className="space-y-3">
          {issues.length === 0 && (
            <div className="p-6 rounded-xl border border-emerald-200 dark:border-emerald-900 bg-emerald-50 dark:bg-emerald-950/30 text-sm text-emerald-700 dark:text-emerald-300 flex items-center gap-2">
              <CheckCircle2 className="w-5 h-5" /> No validation issues detected.
            </div>
          )}
          {issues.map((iss) => (
            <div
              key={iss.id}
              className={`rounded-xl border p-4 flex flex-wrap items-start justify-between gap-3 ${
                iss.is_resolved ? 'opacity-60 border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900' : SEV_STYLE[iss.severity]
              }`}
            >
              <div className="space-y-1 max-w-3xl">
                <div className="flex items-center gap-2">
                  <span className="px-2 py-0.5 rounded text-[10px] font-bold uppercase bg-white/80 dark:bg-slate-900/80 border border-slate-300 dark:border-slate-700">
                    {iss.severity}
                  </span>
                  <span className="text-sm font-semibold text-slate-900 dark:text-slate-100">{iss.title}</span>
                  <span className="text-[11px] font-mono text-slate-500">({iss.affected_label})</span>
                </div>
                <p className="text-xs text-slate-700 dark:text-slate-300">{iss.explanation}</p>
                <p className="text-xs font-medium text-slate-800 dark:text-slate-200">
                  Suggested Action: <span className="font-normal">{iss.suggested_action}</span>
                </p>
              </div>
              <button
                onClick={() => toggleResolve(iss.id)}
                className="px-3 py-1.5 rounded-lg text-xs font-medium border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 hover:bg-slate-100 dark:hover:bg-slate-800 cursor-pointer"
              >
                {iss.is_resolved ? 'Reopen' : 'Mark Reviewed'}
              </button>
            </div>
          ))}
        </div>
      ) : (
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 dark:bg-slate-800/80">
              <tr>
                <th className="px-4 py-2.5">Timestamp</th>
                <th className="px-4 py-2.5">Action</th>
                <th className="px-4 py-2.5">Summary</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {logs.map((lg) => (
                <tr key={lg.id}>
                  <td className="px-4 py-2.5 font-mono text-[11px] text-slate-500">{new Date(lg.created_at).toLocaleString()}</td>
                  <td className="px-4 py-2.5 font-mono text-blue-600">{lg.action}</td>
                  <td className="px-4 py-2.5">{lg.summary}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};
