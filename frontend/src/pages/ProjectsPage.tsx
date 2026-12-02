import React, { useState } from 'react';
import { Plus, Copy, Archive, Trash2, Edit3, FolderOpen, RotateCcw } from 'lucide-react';
import { api, fmtCurrency, fmtNum } from '../api/client';
import type { NavPageId, Project } from '../types';

interface ProjectsPageProps {
  projects: Project[];
  activeProjectId: number | null;
  onSelectProject: (id: number) => void;
  onNavigate: (page: NavPageId) => void;
  onRefreshProjects: () => Promise<void>;
}

const EMPTY_FORM = {
  name: '',
  location: '',
  building_type: 'Residential',
  construction_type: 'RCC Framed Structure',
  num_floors: 2,
  built_up_area_sqm: 220,
  plot_length_m: 15,
  plot_width_m: 12,
  typical_floor_height_m: 3.0,
  description: '',
  assumptions_notes: '',
};

export const ProjectsPage: React.FC<ProjectsPageProps> = ({
  projects,
  activeProjectId,
  onSelectProject,
  onNavigate,
  onRefreshProjects,
}) => {
  const [showForm, setShowForm] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const openCreate = () => {
    setEditingId(null);
    setForm(EMPTY_FORM);
    setShowForm(true);
  };

  const openEdit = (p: Project) => {
    setEditingId(p.id);
    setForm({
      name: p.name,
      location: p.location,
      building_type: p.building_type,
      construction_type: p.construction_type,
      num_floors: p.num_floors,
      built_up_area_sqm: p.built_up_area_sqm,
      plot_length_m: p.plot_length_m,
      plot_width_m: p.plot_width_m,
      typical_floor_height_m: p.typical_floor_height_m,
      description: p.description,
      assumptions_notes: p.assumptions_notes,
    });
    setShowForm(true);
  };

  const submitForm = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      if (editingId) {
        await api.put(`/api/projects/${editingId}`, form);
      } else {
        const created = await api.post<Project>('/api/projects', form);
        onSelectProject(created.id);
      }
      setShowForm(false);
      await onRefreshProjects();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to save project');
    } finally {
      setBusy(false);
    }
  };

  const handleAction = async (fn: () => Promise<unknown>) => {
    setBusy(true);
    setError(null);
    try {
      await fn();
      await onRefreshProjects();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Action failed');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-slate-50">Projects Portfolio</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Create, duplicate, edit, archive, or restore the G+2 residential demo project.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => handleAction(() => api.post('/api/projects/demo/reset'))}
            disabled={busy}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 cursor-pointer"
          >
            <RotateCcw className="w-3.5 h-3.5" /> Reset G+2 Demo
          </button>
          <button
            onClick={openCreate}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-blue-600 hover:bg-blue-700 text-white cursor-pointer"
          >
            <Plus className="w-3.5 h-3.5" /> New Project
          </button>
        </div>
      </div>

      {error && <div className="p-3 rounded-lg bg-red-50 dark:bg-red-950/40 text-red-700 dark:text-red-300 text-xs">{error}</div>}

      {showForm && (
        <form
          onSubmit={submitForm}
          className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-4"
        >
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold">{editingId ? 'Edit Project' : 'Create New Construction Project'}</h2>
            <button type="button" onClick={() => setShowForm(false)} className="text-xs text-slate-500 hover:underline">
              Cancel
            </button>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
            <label className="space-y-1">
              <span className="font-medium text-slate-600 dark:text-slate-300">Project Name *</span>
              <input
                required
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800"
                placeholder="e.g. Horizon Commercial Annex"
              />
            </label>
            <label className="space-y-1">
              <span className="font-medium text-slate-600 dark:text-slate-300">Location</span>
              <input
                value={form.location}
                onChange={(e) => setForm({ ...form, location: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800"
                placeholder="City, State"
              />
            </label>
            <label className="space-y-1">
              <span className="font-medium text-slate-600 dark:text-slate-300">Building Type</span>
              <input
                value={form.building_type}
                onChange={(e) => setForm({ ...form, building_type: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800"
              />
            </label>
            <label className="space-y-1">
              <span className="font-medium text-slate-600 dark:text-slate-300">Construction Type</span>
              <input
                value={form.construction_type}
                onChange={(e) => setForm({ ...form, construction_type: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800"
              />
            </label>
            <label className="space-y-1">
              <span className="font-medium text-slate-600 dark:text-slate-300">Number of Floors</span>
              <input
                type="number"
                min={1}
                value={form.num_floors}
                onChange={(e) => setForm({ ...form, num_floors: Number(e.target.value) })}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800"
              />
            </label>
            <label className="space-y-1">
              <span className="font-medium text-slate-600 dark:text-slate-300">Built-Up Area (m²)</span>
              <input
                type="number"
                step="0.1"
                min={0}
                value={form.built_up_area_sqm}
                onChange={(e) => setForm({ ...form, built_up_area_sqm: Number(e.target.value) })}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800"
              />
            </label>
            <label className="space-y-1">
              <span className="font-medium text-slate-600 dark:text-slate-300">Plot Length (m)</span>
              <input
                type="number"
                step="0.1"
                min={0}
                value={form.plot_length_m}
                onChange={(e) => setForm({ ...form, plot_length_m: Number(e.target.value) })}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800"
              />
            </label>
            <label className="space-y-1">
              <span className="font-medium text-slate-600 dark:text-slate-300">Plot Width (m)</span>
              <input
                type="number"
                step="0.1"
                min={0}
                value={form.plot_width_m}
                onChange={(e) => setForm({ ...form, plot_width_m: Number(e.target.value) })}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800"
              />
            </label>
            <label className="space-y-1">
              <span className="font-medium text-slate-600 dark:text-slate-300">Typical Floor Height (m)</span>
              <input
                type="number"
                step="0.05"
                min={1}
                value={form.typical_floor_height_m}
                onChange={(e) => setForm({ ...form, typical_floor_height_m: Number(e.target.value) })}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800"
              />
            </label>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
            <label className="space-y-1">
              <span className="font-medium text-slate-600 dark:text-slate-300">Description</span>
              <textarea
                rows={2}
                value={form.description}
                onChange={(e) => setForm({ ...form, description: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800"
              />
            </label>
            <label className="space-y-1">
              <span className="font-medium text-slate-600 dark:text-slate-300">Project-Specific Assumptions</span>
              <textarea
                rows={2}
                value={form.assumptions_notes}
                onChange={(e) => setForm({ ...form, assumptions_notes: e.target.value })}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800"
              />
            </label>
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="submit"
              disabled={busy}
              className="px-4 py-2 rounded-lg text-xs font-semibold bg-blue-600 hover:bg-blue-700 text-white cursor-pointer"
            >
              {busy ? 'Saving...' : editingId ? 'Save Changes' : 'Create Project'}
            </button>
          </div>
        </form>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
        {projects.map((p) => {
          const isCurrent = p.id === activeProjectId;
          return (
            <div
              key={p.id}
              className={`rounded-xl border p-5 bg-white dark:bg-slate-900 flex flex-col justify-between gap-4 ${
                isCurrent ? 'border-blue-500 ring-1 ring-blue-500/30' : 'border-slate-200 dark:border-slate-800'
              }`}
            >
              <div className="space-y-2">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="text-sm font-bold text-slate-900 dark:text-slate-100">{p.name}</div>
                    <div className="text-xs text-slate-500 dark:text-slate-400 font-mono">{p.code}</div>
                  </div>
                  <span
                    className={`px-2 py-0.5 rounded-full text-[10px] font-semibold uppercase ${
                      p.status === 'active'
                        ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300'
                        : 'bg-slate-200 text-slate-600 dark:bg-slate-800 dark:text-slate-400'
                    }`}
                  >
                    {p.status}
                  </span>
                </div>
                <p className="text-xs text-slate-600 dark:text-slate-400 line-clamp-2">{p.description || 'No description provided.'}</p>
                <div className="grid grid-cols-3 gap-2 pt-2 text-xs">
                  <div className="p-2 rounded-lg bg-slate-50 dark:bg-slate-800/50">
                    <div className="text-[10px] text-slate-500">Area</div>
                    <div className="font-mono font-semibold">{fmtNum(p.built_up_area_sqm, 0)} m²</div>
                  </div>
                  <div className="p-2 rounded-lg bg-slate-50 dark:bg-slate-800/50">
                    <div className="text-[10px] text-slate-500">Elements</div>
                    <div className="font-mono font-semibold">{p.element_count}</div>
                  </div>
                  <div className="p-2 rounded-lg bg-slate-50 dark:bg-slate-800/50">
                    <div className="text-[10px] text-slate-500">Est. Cost</div>
                    <div className="font-mono font-semibold text-blue-600 dark:text-blue-400">
                      {fmtCurrency(p.estimated_cost)}
                    </div>
                  </div>
                </div>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2 pt-3 border-t border-slate-200 dark:border-slate-800">
                <button
                  onClick={() => {
                    onSelectProject(p.id);
                    onNavigate('elements');
                  }}
                  className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs font-medium bg-blue-600 hover:bg-blue-700 text-white cursor-pointer"
                >
                  <FolderOpen className="w-3.5 h-3.5" /> Open
                </button>
                <div className="flex items-center gap-1">
                  <button
                    onClick={() => openEdit(p)}
                    className="p-1.5 rounded-lg text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800 cursor-pointer"
                    title="Edit project"
                  >
                    <Edit3 className="w-3.5 h-3.5" />
                  </button>
                  <button
                    onClick={() => handleAction(() => api.post(`/api/projects/${p.id}/duplicate`))}
                    className="p-1.5 rounded-lg text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800 cursor-pointer"
                    title="Duplicate project"
                  >
                    <Copy className="w-3.5 h-3.5" />
                  </button>
                  <button
                    onClick={() => handleAction(() => api.post(`/api/projects/${p.id}/archive`))}
                    className="p-1.5 rounded-lg text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800 cursor-pointer"
                    title={p.status === 'archived' ? 'Unarchive project' : 'Archive project'}
                  >
                    <Archive className="w-3.5 h-3.5" />
                  </button>
                  <button
                    onClick={() => handleAction(() => api.del(`/api/projects/${p.id}`))}
                    className="p-1.5 rounded-lg text-rose-500 hover:bg-rose-50 dark:hover:bg-rose-950/40 cursor-pointer"
                    title="Delete project"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
