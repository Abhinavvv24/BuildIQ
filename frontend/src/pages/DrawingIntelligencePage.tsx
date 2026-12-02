import React, { useEffect, useState } from 'react';
import { Upload, CheckSquare, Plus, ArrowDownToLine, AlertCircle } from 'lucide-react';
import { api } from '../api/client';
import type { DrawingUploadItem } from '../types';

interface Props {
  projectId: number | null;
  onProjectChanged: () => void;
}

export const DrawingIntelligencePage: React.FC<Props> = ({ projectId, onProjectChanged }) => {
  const [drawings, setDrawings] = useState<DrawingUploadItem[]>([]);
  const [selected, setSelected] = useState<DrawingUploadItem | null>(null);
  const [uploading, setUploading] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [manual, setManual] = useState({ label: '', element_type: 'slab', length_m: 5.0, width_m: 4.0, height_or_depth_m: 0.0, thickness_m: 0.125, count: 1 });

  const load = async () => {
    if (!projectId) return;
    const rows = await api.get<DrawingUploadItem[]>(`/api/projects/${projectId}/drawings`);
    setDrawings(rows);
    if (rows.length > 0) {
      const keep = selected ? rows.find((r) => r.id === selected.id) : null;
      setSelected(keep || rows[0]);
    } else {
      setSelected(null);
    }
  };

  useEffect(() => {
    load();
  }, [projectId]);

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file || !projectId) return;
    setUploading(true);
    setError(null);
    setMessage(null);
    const fd = new FormData();
    fd.append('file', file);
    try {
      const uploaded = await api.upload<DrawingUploadItem>(`/api/projects/${projectId}/drawings/upload`, fd);
      await load();
      setSelected(uploaded);
      setMessage(`Uploaded '${uploaded.original_filename}'. Review and verify dimensions before importing.`);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Upload failed');
    } finally {
      setUploading(false);
    }
  };

  const toggleVerify = async (detId: number, current: boolean) => {
    await api.put(`/api/drawing-elements/${detId}`, { is_verified: !current });
    await load();
  };

  const updateDim = async (detId: number, patch: Record<string, unknown>) => {
    await api.put(`/api/drawing-elements/${detId}`, patch);
    await load();
  };

  const addManualRow = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected) return;
    await api.post(`/api/drawings/${selected.id}/elements`, { ...manual, is_verified: true });
    setManual({ label: '', element_type: 'slab', length_m: 5.0, width_m: 4.0, height_or_depth_m: 0.0, thickness_m: 0.125, count: 1 });
    await load();
  };

  const importVerified = async () => {
    if (!selected) return;
    setError(null);
    try {
      const res = await api.post<{ imported_count: number }>(`/api/drawings/${selected.id}/import-verified`);
      setMessage(`Imported ${res.imported_count} verified drawing element(s) into project Building Elements & recalculated BOQ.`);
      await load();
      onProjectChanged();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Import failed');
    }
  };

  if (!projectId) return <div className="text-sm text-slate-500">Select a project first.</div>;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-slate-50">Drawing-Assisted Quantity Takeoff</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Upload PDF, PNG, or JPG drawings, preview sheets, inspect extracted annotations, manually verify dimensions, and import into BuildIQ.
          </p>
        </div>
        <label className="inline-flex items-center gap-2 px-3 py-2 rounded-lg text-xs font-semibold bg-blue-600 hover:bg-blue-700 text-white cursor-pointer">
          <Upload className="w-3.5 h-3.5" />
          <span>{uploading ? 'Processing Drawing...' : 'Upload Drawing (PDF / PNG / JPG)'}</span>
          <input type="file" accept=".pdf,.png,.jpg,.jpeg" onChange={handleUpload} className="hidden" />
        </label>
      </div>

      <div className="p-3 rounded-lg bg-blue-50 dark:bg-blue-950/30 border border-blue-200 dark:border-blue-900/50 text-xs text-blue-800 dark:text-blue-300 flex items-center gap-2">
        <AlertCircle className="w-4 h-4 shrink-0" />
        <span>
          Human-in-the-Loop Verification Policy: Automated PDF text/dimension parsing is assistive only. No detected measurement enters project quantities until explicitly verified by the engineer.
        </span>
      </div>

      {error && <div className="p-3 rounded-lg bg-red-50 dark:bg-red-950/40 text-red-700 dark:text-red-300 text-xs">{error}</div>}
      {message && <div className="p-3 rounded-lg bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300 text-xs">{message}</div>}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-3 space-y-2">
          <div className="text-xs font-semibold uppercase tracking-wider text-slate-500">Project Drawings ({drawings.length})</div>
          {drawings.length === 0 && (
            <div className="p-4 rounded-xl border border-dashed border-slate-300 dark:border-slate-700 text-xs text-slate-500">
              Upload a PDF structural/architectural plan or PNG/JPG sheet to begin assisted takeoff.
            </div>
          )}
          {drawings.map((d) => (
            <button
              key={d.id}
              onClick={() => setSelected(d)}
              className={`w-full text-left p-3 rounded-xl border text-xs transition-colors cursor-pointer ${
                selected?.id === d.id
                  ? 'border-blue-500 bg-blue-50/70 dark:bg-blue-950/30'
                  : 'border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900'
              }`}
            >
              <div className="font-semibold truncate">{d.original_filename}</div>
              <div className="text-[11px] text-slate-500 mt-0.5 uppercase">
                {d.file_type} • {d.page_count} pg • {d.status.replace('_', ' ')}
              </div>
            </button>
          ))}
        </div>

        <div className="lg:col-span-9 space-y-5">
          {selected ? (
            <>
              <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
                <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 space-y-2">
                  <div className="text-xs font-semibold">Drawing Sheet Preview (Page 1)</div>
                  {selected.preview_url ? (
                    <img
                      src={selected.preview_url}
                      alt={selected.original_filename}
                      className="w-full max-h-80 object-contain rounded-lg border border-slate-200 dark:border-slate-800 bg-slate-100 dark:bg-slate-950"
                    />
                  ) : (
                    <div className="py-12 text-center text-xs text-slate-500">Preview unavailable</div>
                  )}
                  <p className="text-[11px] text-slate-500">{selected.analysis_notes}</p>
                </div>

                <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 space-y-2">
                  <div className="text-xs font-semibold">Extracted Text &amp; Annotations</div>
                  <pre className="h-72 overflow-y-auto p-3 rounded-lg bg-slate-50 dark:bg-slate-950 text-[11px] font-mono text-slate-700 dark:text-slate-300 whitespace-pre-wrap">
                    {selected.extracted_text || 'No embedded vector text found.'}
                  </pre>
                </div>
              </div>

              <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h2 className="text-sm font-semibold">Detected &amp; Marked Elements (Verify Before Importing)</h2>
                  <button
                    onClick={importVerified}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-emerald-600 hover:bg-emerald-700 text-white cursor-pointer"
                  >
                    <ArrowDownToLine className="w-3.5 h-3.5" /> Import Verified to Project
                  </button>
                </div>

                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-slate-50 dark:bg-slate-800/80">
                      <tr>
                        <th className="px-3 py-2">Verify</th>
                        <th className="px-3 py-2">Label</th>
                        <th className="px-3 py-2">Type</th>
                        <th className="px-3 py-2">L (m)</th>
                        <th className="px-3 py-2">W (m)</th>
                        <th className="px-3 py-2">H (m)</th>
                        <th className="px-3 py-2">T (m)</th>
                        <th className="px-3 py-2">Qty</th>
                        <th className="px-3 py-2">Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                      {selected.detected_elements.map((det) => (
                        <tr key={det.id}>
                          <td className="px-3 py-2">
                            <button
                              onClick={() => toggleVerify(det.id, det.is_verified)}
                              disabled={det.imported_element_id !== null}
                              className={`p-1 rounded cursor-pointer ${det.is_verified ? 'text-emerald-600' : 'text-slate-400'}`}
                            >
                              <CheckSquare className="w-4 h-4" />
                            </button>
                          </td>
                          <td className="px-3 py-2 font-medium">{det.label}</td>
                          <td className="px-3 py-2 font-mono text-[11px]">{det.element_type}</td>
                          <td className="px-3 py-2">
                            <input type="number" step="0.01" defaultValue={det.length_m} onBlur={(e) => updateDim(det.id, { length_m: Number(e.target.value) })} className="w-16 px-1.5 py-1 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 font-mono" />
                          </td>
                          <td className="px-3 py-2">
                            <input type="number" step="0.01" defaultValue={det.width_m} onBlur={(e) => updateDim(det.id, { width_m: Number(e.target.value) })} className="w-16 px-1.5 py-1 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 font-mono" />
                          </td>
                          <td className="px-3 py-2">
                            <input type="number" step="0.01" defaultValue={det.height_or_depth_m} onBlur={(e) => updateDim(det.id, { height_or_depth_m: Number(e.target.value) })} className="w-16 px-1.5 py-1 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 font-mono" />
                          </td>
                          <td className="px-3 py-2">
                            <input type="number" step="0.005" defaultValue={det.thickness_m} onBlur={(e) => updateDim(det.id, { thickness_m: Number(e.target.value) })} className="w-16 px-1.5 py-1 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 font-mono" />
                          </td>
                          <td className="px-3 py-2">
                            <input type="number" min={1} defaultValue={det.count} onBlur={(e) => updateDim(det.id, { count: Number(e.target.value) })} className="w-14 px-1.5 py-1 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 font-mono" />
                          </td>
                          <td className="px-3 py-2 text-[11px]">
                            {det.imported_element_id ? (
                              <span className="text-emerald-600 font-semibold">Imported #{det.imported_element_id}</span>
                            ) : det.is_verified ? (
                              <span className="text-blue-600 font-semibold">Verified</span>
                            ) : (
                              <span className="text-amber-600">Needs Review</span>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                <form onSubmit={addManualRow} className="pt-3 border-t border-slate-200 dark:border-slate-800 grid grid-cols-2 sm:grid-cols-8 gap-2 text-xs items-end">
                  <label className="col-span-2 space-y-1">
                    <span className="font-medium">Manual Takeoff Mark *</span>
                    <input required value={manual.label} onChange={(e) => setManual({ ...manual, label: e.target.value })} placeholder="e.g. Balcony Slab S4" className="w-full px-2 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800" />
                  </label>
                  <label className="space-y-1">
                    <span className="font-medium">Type</span>
                    <select value={manual.element_type} onChange={(e) => setManual({ ...manual, element_type: e.target.value })} className="w-full px-2 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800">
                      <option value="slab">Slab</option>
                      <option value="column">Column</option>
                      <option value="beam">Beam</option>
                      <option value="isolated_footing">Footing</option>
                      <option value="external_wall">Ext Wall</option>
                      <option value="flooring">Flooring</option>
                    </select>
                  </label>
                  <label className="space-y-1"><span>L (m)</span><input type="number" step="0.01" value={manual.length_m} onChange={(e) => setManual({ ...manual, length_m: Number(e.target.value) })} className="w-full px-2 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 font-mono" /></label>
                  <label className="space-y-1"><span>W (m)</span><input type="number" step="0.01" value={manual.width_m} onChange={(e) => setManual({ ...manual, width_m: Number(e.target.value) })} className="w-full px-2 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 font-mono" /></label>
                  <label className="space-y-1"><span>H (m)</span><input type="number" step="0.01" value={manual.height_or_depth_m} onChange={(e) => setManual({ ...manual, height_or_depth_m: Number(e.target.value) })} className="w-full px-2 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 font-mono" /></label>
                  <label className="space-y-1"><span>T (m)</span><input type="number" step="0.005" value={manual.thickness_m} onChange={(e) => setManual({ ...manual, thickness_m: Number(e.target.value) })} className="w-full px-2 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 font-mono" /></label>
                  <button type="submit" className="inline-flex items-center justify-center gap-1 px-3 py-2 rounded-lg bg-slate-900 dark:bg-blue-600 text-white font-semibold cursor-pointer">
                    <Plus className="w-3.5 h-3.5" /> Mark
                  </button>
                </form>
              </div>
            </>
          ) : null}
        </div>
      </div>
    </div>
  );
};
