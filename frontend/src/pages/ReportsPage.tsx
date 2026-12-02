import React, { useEffect, useState } from 'react';
import { FileText, FileSpreadsheet, Download } from 'lucide-react';
import { api } from '../api/client';

interface Catalog {
  pdf_types: Array<{ id: string; title: string }>;
  excel_types: Array<{ id: string; title: string }>;
  sections: string[];
}

interface ReportItem {
  id: number;
  report_type: string;
  format: string;
  filename: string;
  download_url: string;
  generated_at: string;
}

interface Props {
  projectId: number | null;
}

export const ReportsPage: React.FC<Props> = ({ projectId }) => {
  const [catalog, setCatalog] = useState<Catalog | null>(null);
  const [history, setHistory] = useState<ReportItem[]>([]);
  const [selectedPdf, setSelectedPdf] = useState('complete_project_report');
  const [selectedSections, setSelectedSections] = useState<string[]>([]);
  const [selectedExcel, setSelectedExcel] = useState('boq_workbook');
  const [busy, setBusy] = useState(false);

  const load = async () => {
    const cat = await api.get<Catalog>('/api/reports/catalog');
    setCatalog(cat);
    if (selectedSections.length === 0) setSelectedSections(cat.sections);
    if (projectId) {
      const h = await api.get<ReportItem[]>(`/api/projects/${projectId}/reports`);
      setHistory(h);
    }
  };

  useEffect(() => {
    load();
  }, [projectId]);

  const generatePdf = async () => {
    if (!projectId) return;
    setBusy(true);
    try {
      const res = await api.post<ReportItem>(`/api/projects/${projectId}/reports/pdf`, {
        report_type: selectedPdf,
        sections: selectedPdf === 'complete_project_report' ? selectedSections : null,
      });
      await load();
      window.open(res.download_url, '_blank');
    } finally {
      setBusy(false);
    }
  };

  const generateExcel = async () => {
    if (!projectId) return;
    setBusy(true);
    try {
      const res = await api.post<ReportItem>(`/api/projects/${projectId}/reports/excel`, {
        workbook_type: selectedExcel,
      });
      await load();
      window.open(res.download_url, '_blank');
    } finally {
      setBusy(false);
    }
  };

  const toggleSec = (sec: string) => {
    setSelectedSections((prev) => (prev.includes(sec) ? prev.filter((s) => s !== sec) : [...prev, sec]));
  };

  if (!projectId) return <div className="text-sm text-slate-500">Select a project first.</div>;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900 dark:text-slate-50">Professional PDF &amp; Excel Reporting Center</h1>
        <p className="text-xs text-slate-500 dark:text-slate-400">
          Generate branded ReportLab PDF dossiers with selectable sections and openpyxl Excel workbooks with live formulas.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-4">
          <div className="flex items-center gap-2 text-sm font-bold">
            <FileText className="w-4 h-4 text-rose-600" /> PDF Report Generator (11 Templates)
          </div>
          <label className="block space-y-1 text-xs">
            <span className="font-medium">Report Template</span>
            <select
              value={selectedPdf}
              onChange={(e) => setSelectedPdf(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800"
            >
              {catalog?.pdf_types.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.title}
                </option>
              ))}
            </select>
          </label>

          {selectedPdf === 'complete_project_report' && catalog && (
            <div className="space-y-2">
              <div className="text-xs font-medium text-slate-600 dark:text-slate-300">Select Sections to Include:</div>
              <div className="grid grid-cols-2 gap-2 text-xs">
                {catalog.sections.map((sec) => (
                  <label key={sec} className="flex items-center gap-2 p-2 rounded-lg border border-slate-200 dark:border-slate-800 cursor-pointer">
                    <input type="checkbox" checked={selectedSections.includes(sec)} onChange={() => toggleSec(sec)} />
                    <span className="capitalize">{sec.replace(/_/g, ' ')}</span>
                  </label>
                ))}
              </div>
            </div>
          )}

          <button
            onClick={generatePdf}
            disabled={busy}
            className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-lg bg-rose-600 hover:bg-rose-700 text-white text-xs font-semibold cursor-pointer"
          >
            <Download className="w-4 h-4" /> {busy ? 'Generating...' : 'Generate & Download PDF'}
          </button>
        </div>

        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-4 flex flex-col justify-between">
          <div className="space-y-4">
            <div className="flex items-center gap-2 text-sm font-bold">
              <FileSpreadsheet className="w-4 h-4 text-emerald-600" /> Excel Workbook Generator (7 Formula Workbooks)
            </div>
            <label className="block space-y-1 text-xs">
              <span className="font-medium">Workbook Type</span>
              <select
                value={selectedExcel}
                onChange={(e) => setSelectedExcel(e.target.value)}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800"
              >
                {catalog?.excel_types.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.title}
                  </option>
                ))}
              </select>
            </label>
            <p className="text-xs text-slate-500">
              Includes formatted headers, units, live Excel formulas (<code>=SUM(...)</code>, <code>=D2*F2</code>, <code>=MAX(0,...)</code>), subtotals, and grand totals.
            </p>
          </div>

          <button
            onClick={generateExcel}
            disabled={busy}
            className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold cursor-pointer"
          >
            <Download className="w-4 h-4" /> {busy ? 'Generating...' : 'Generate & Download Excel (.xlsx)'}
          </button>
        </div>
      </div>

      <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden">
        <div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800 text-xs font-semibold">
          Generated Reports History ({history.length})
        </div>
        <table className="w-full text-left text-xs">
          <thead className="bg-slate-50 dark:bg-slate-800/80">
            <tr>
              <th className="px-4 py-2.5">Report</th>
              <th className="px-4 py-2.5">Format</th>
              <th className="px-4 py-2.5">Generated At</th>
              <th className="px-4 py-2.5 text-right">Download</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
            {history.length === 0 && (
              <tr><td colSpan={4} className="px-4 py-6 text-center text-slate-500">No reports generated for this project yet.</td></tr>
            )}
            {history.map((r) => (
              <tr key={r.id}>
                <td className="px-4 py-2.5 font-medium">{r.filename}</td>
                <td className="px-4 py-2.5 uppercase font-mono">{r.format}</td>
                <td className="px-4 py-2.5 font-mono text-[11px] text-slate-500">{new Date(r.generated_at).toLocaleString()}</td>
                <td className="px-4 py-2.5 text-right">
                  <a href={r.download_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-blue-600 hover:underline font-semibold">
                    <Download className="w-3.5 h-3.5" /> Download
                  </a>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
