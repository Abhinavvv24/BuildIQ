import React, { useEffect, useState } from 'react';
import { Plus, Trash2, Edit3 } from 'lucide-react';
import { api, fmtNum } from '../api/client';
import { WhyButton } from '../components/WhyButton';
import type { BuildingElement } from '../types';

const ELEMENT_TYPES = [
  { value: 'slab', label: 'RCC Slab', group: 'Concrete' },
  { value: 'foundation', label: 'Strip / Continuous Foundation', group: 'Concrete' },
  { value: 'isolated_footing', label: 'Isolated Footing (Pad + Optional Trapezoid)', group: 'Concrete' },
  { value: 'raft_foundation', label: 'Raft Foundation', group: 'Concrete' },
  { value: 'column', label: 'RCC Column', group: 'Concrete' },
  { value: 'beam', label: 'RCC Beam', group: 'Concrete' },
  { value: 'staircase', label: 'RCC Staircase (Waist-Slab Geometric)', group: 'Concrete' },
  { value: 'concrete_wall', label: 'RCC Shear / Concrete Wall', group: 'Concrete' },
  { value: 'pcc_bed', label: 'PCC Bed', group: 'Concrete' },
  { value: 'excavation', label: 'Earthwork Excavation', group: 'Earthwork' },
  { value: 'reinforcement', label: 'Reinforcement Steel (Explicit BBS)', group: 'Reinforcement' },
  { value: 'brick_masonry', label: 'Brick Masonry', group: 'Masonry' },
  { value: 'block_masonry', label: 'Block Masonry', group: 'Masonry' },
  { value: 'internal_wall', label: 'Internal Masonry Wall', group: 'Masonry' },
  { value: 'external_wall', label: 'External Masonry Wall', group: 'Masonry' },
  { value: 'partition_wall', label: 'Partition Wall', group: 'Masonry' },
  { value: 'internal_plaster', label: 'Internal Plaster', group: 'Finishing' },
  { value: 'external_plaster', label: 'External Plaster', group: 'Finishing' },
  { value: 'flooring', label: 'Flooring', group: 'Finishing' },
  { value: 'tiling', label: 'Wall / Wet-Area Tiling', group: 'Finishing' },
  { value: 'painting', label: 'Painting', group: 'Finishing' },
  { value: 'waterproofing', label: 'Waterproofing', group: 'Finishing' },
];

interface Props {
  projectId: number | null;
  onOpenTrace: (traceId: number) => void;
  onProjectChanged: () => void;
}

export const BuildingElementsPage: React.FC<Props> = ({ projectId, onOpenTrace, onProjectChanged }) => {
  const [elements, setElements] = useState<BuildingElement[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [filterCat, setFilterCat] = useState('all');
  const [showForm, setShowForm] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);

  const [name, setName] = useState('');
  const [elementType, setElementType] = useState('slab');
  const [floorLevel, setFloorLevel] = useState('Ground Floor');
  const [count, setCount] = useState(1);
  const [lengthM, setLengthM] = useState(5.0);
  const [widthM, setWidthM] = useState(4.0);
  const [heightM, setHeightM] = useState(3.0);
  const [thicknessM, setThicknessM] = useState(0.125);
  const [openingsSqm, setOpeningsSqm] = useState(0);
  const [concreteGrade, setConcreteGrade] = useState('M20');
  const [mortarRatio, setMortarRatio] = useState('1:6');
  const [includeFormwork, setIncludeFormwork] = useState(true);
  const [notes, setNotes] = useState('');
  // Type-specific fields
  const [explicitSteelKg, setExplicitSteelKg] = useState(500);
  const [riserM, setRiserM] = useState(0.15);
  const [treadM, setTreadM] = useState(0.25);
  const [numSteps, setNumSteps] = useState(18);
  const [tileMm, setTileMm] = useState(600);
  const [faces, setFaces] = useState(1);

  const loadElements = async () => {
    if (!projectId) return;
    setLoading(true);
    setError(null);
    try {
      const rows = await api.get<BuildingElement[]>(`/api/projects/${projectId}/elements`);
      setElements(rows);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Failed to load elements');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadElements();
  }, [projectId]);

  const startEdit = (el: BuildingElement) => {
    setEditingId(el.id);
    setName(el.name);
    setElementType(el.element_type);
    setFloorLevel(el.floor_level);
    setCount(el.count);
    setLengthM(el.length_m);
    setWidthM(el.width_m);
    setHeightM(el.height_or_depth_m);
    setThicknessM(el.thickness_m);
    setOpeningsSqm(el.openings_area_sqm);
    setConcreteGrade(el.concrete_grade || 'M20');
    setMortarRatio(el.mortar_ratio || '1:6');
    setIncludeFormwork(el.include_formwork);
    setNotes(el.notes || '');
    setExplicitSteelKg(Number(el.extra_params?.explicit_weight_kg ?? 500));
    setRiserM(Number(el.extra_params?.riser_m ?? 0.15));
    setTreadM(Number(el.extra_params?.tread_m ?? 0.25));
    setNumSteps(Number(el.extra_params?.num_steps ?? 18));
    setTileMm(Number(el.extra_params?.tile_length_mm ?? 600));
    setFaces(Number(el.extra_params?.faces ?? 1));
    setShowForm(true);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!projectId) return;
    setError(null);
    const extra_params: Record<string, unknown> = {};
    if (elementType === 'reinforcement') {
      extra_params.explicit_weight_kg = explicitSteelKg;
      extra_params.steel_grade = 'Fe500';
    } else if (elementType === 'staircase') {
      extra_params.riser_m = riserM;
      extra_params.tread_m = treadM;
      extra_params.num_steps = numSteps;
      extra_params.stair_width_m = widthM;
      extra_params.waist_thickness_m = thicknessM;
    } else if (elementType === 'flooring' || elementType === 'tiling') {
      extra_params.tile_length_mm = tileMm;
      extra_params.tile_width_mm = tileMm;
    } else if (elementType.includes('plaster') || elementType === 'painting') {
      extra_params.faces = faces;
    }

    const payload = {
      name,
      element_type: elementType,
      floor_level: floorLevel,
      count,
      length_m: lengthM,
      width_m: widthM,
      height_or_depth_m: heightM,
      thickness_m: thicknessM,
      openings_area_sqm: openingsSqm,
      concrete_grade: concreteGrade,
      mortar_ratio: mortarRatio,
      include_formwork: includeFormwork,
      extra_params,
      notes,
    };

    try {
      if (editingId) {
        await api.put(`/api/elements/${editingId}`, payload);
      } else {
        await api.post(`/api/projects/${projectId}/elements`, payload);
      }
      setShowForm(false);
      setEditingId(null);
      await loadElements();
      onProjectChanged();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Save failed');
    }
  };

  const handleDelete = async (id: number) => {
    try {
      await api.del(`/api/elements/${id}`);
      await loadElements();
      onProjectChanged();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Delete failed');
    }
  };

  if (!projectId) return <div className="text-sm text-slate-500">Select or create a project first.</div>;

  const filtered = filterCat === 'all' ? elements : elements.filter((e) => e.category === filterCat);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-slate-50">Building Elements</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Define structural concrete, masonry, finishing, and explicit BBS reinforcement elements. Edits trigger automatic recalculation.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <select
            value={filterCat}
            onChange={(e) => setFilterCat(e.target.value)}
            className="text-xs px-2.5 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800"
          >
            <option value="all">All Categories</option>
            <option value="concrete">Concrete</option>
            <option value="masonry">Masonry</option>
            <option value="finishing">Finishing</option>
            <option value="reinforcement">Reinforcement (BBS)</option>
            <option value="earthwork">Earthwork</option>
          </select>
          <button
            onClick={() => {
              setEditingId(null);
              setName('');
              setShowForm(true);
            }}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-blue-600 hover:bg-blue-700 text-white cursor-pointer"
          >
            <Plus className="w-3.5 h-3.5" /> Add Element
          </button>
        </div>
      </div>

      {error && <div className="p-3 rounded-lg bg-red-50 dark:bg-red-950/40 text-red-700 dark:text-red-300 text-xs">{error}</div>}

      {showForm && (
        <form onSubmit={handleSave} className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold">{editingId ? 'Edit Building Element' : 'Add Building Element'}</h2>
            <button type="button" onClick={() => setShowForm(false)} className="text-xs text-slate-500 hover:underline">
              Cancel
            </button>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
            <label className="space-y-1">
              <span className="font-medium">Element Name *</span>
              <input required value={name} onChange={(e) => setName(e.target.value)} className="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800" placeholder="e.g. First Floor Slab S2" />
            </label>
            <label className="space-y-1">
              <span className="font-medium">Element Type</span>
              <select value={elementType} onChange={(e) => setElementType(e.target.value)} className="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800">
                {ELEMENT_TYPES.map((t) => (
                  <option key={t.value} value={t.value}>
                    [{t.group}] {t.label}
                  </option>
                ))}
              </select>
            </label>
            <label className="space-y-1">
              <span className="font-medium">Floor / Zone</span>
              <input value={floorLevel} onChange={(e) => setFloorLevel(e.target.value)} className="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800" />
            </label>
            <label className="space-y-1">
              <span className="font-medium">Count (Nos)</span>
              <input type="number" min={1} value={count} onChange={(e) => setCount(Number(e.target.value))} className="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800" />
            </label>

            {elementType === 'reinforcement' ? (
              <label className="space-y-1 sm:col-span-2">
                <span className="font-medium">Explicit BBS Weight (kg) — Never derived from concrete volume</span>
                <input type="number" step="0.1" min={0} value={explicitSteelKg} onChange={(e) => setExplicitSteelKg(Number(e.target.value))} className="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800" />
              </label>
            ) : (
              <>
                <label className="space-y-1">
                  <span className="font-medium">Length (m)</span>
                  <input type="number" step="0.001" min={0} value={lengthM} onChange={(e) => setLengthM(Number(e.target.value))} className="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800" />
                </label>
                <label className="space-y-1">
                  <span className="font-medium">Width (m)</span>
                  <input type="number" step="0.001" min={0} value={widthM} onChange={(e) => setWidthM(Number(e.target.value))} className="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800" />
                </label>
                <label className="space-y-1">
                  <span className="font-medium">Height / Depth (m)</span>
                  <input type="number" step="0.001" min={0} value={heightM} onChange={(e) => setHeightM(Number(e.target.value))} className="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800" />
                </label>
                <label className="space-y-1">
                  <span className="font-medium">Thickness (m)</span>
                  <input type="number" step="0.001" min={0} value={thicknessM} onChange={(e) => setThicknessM(Number(e.target.value))} className="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800" />
                </label>
              </>
            )}

            <label className="space-y-1">
              <span className="font-medium">Openings Deduction (m²)</span>
              <input type="number" step="0.01" min={0} value={openingsSqm} onChange={(e) => setOpeningsSqm(Number(e.target.value))} className="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800" />
            </label>
            <label className="space-y-1">
              <span className="font-medium">Concrete Grade</span>
              <select value={concreteGrade} onChange={(e) => setConcreteGrade(e.target.value)} className="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800">
                <option value="M10">M10</option>
                <option value="M15">M15</option>
                <option value="M20">M20</option>
                <option value="M25">M25</option>
                <option value="M30">M30</option>
              </select>
            </label>
            <label className="space-y-1">
              <span className="font-medium">Mortar Ratio</span>
              <select value={mortarRatio} onChange={(e) => setMortarRatio(e.target.value)} className="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800">
                <option value="1:4">1:4</option>
                <option value="1:5">1:5</option>
                <option value="1:6">1:6</option>
              </select>
            </label>

            {elementType === 'staircase' && (
              <>
                <label className="space-y-1"><span className="font-medium">Riser (m)</span><input type="number" step="0.01" value={riserM} onChange={(e) => setRiserM(Number(e.target.value))} className="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800" /></label>
                <label className="space-y-1"><span className="font-medium">Tread (m)</span><input type="number" step="0.01" value={treadM} onChange={(e) => setTreadM(Number(e.target.value))} className="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800" /></label>
                <label className="space-y-1"><span className="font-medium">No. of Steps</span><input type="number" min={1} value={numSteps} onChange={(e) => setNumSteps(Number(e.target.value))} className="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800" /></label>
              </>
            )}

            {(elementType === 'flooring' || elementType === 'tiling') && (
              <label className="space-y-1">
                <span className="font-medium">Tile Size (mm square)</span>
                <input type="number" value={tileMm} onChange={(e) => setTileMm(Number(e.target.value))} className="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800" />
              </label>
            )}

            {(elementType.includes('plaster') || elementType === 'painting') && (
              <label className="space-y-1">
                <span className="font-medium">Faces (1 or 2)</span>
                <input type="number" min={1} max={2} value={faces} onChange={(e) => setFaces(Number(e.target.value))} className="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800" />
              </label>
            )}

            <label className="flex items-center gap-2 pt-5">
              <input type="checkbox" checked={includeFormwork} onChange={(e) => setIncludeFormwork(e.target.checked)} />
              <span className="font-medium">Include Formwork Area</span>
            </label>
          </div>
          <div className="flex justify-end">
            <button type="submit" className="px-4 py-2 rounded-lg text-xs font-semibold bg-blue-600 hover:bg-blue-700 text-white cursor-pointer">
              {editingId ? 'Update & Recalculate' : 'Save & Calculate'}
            </button>
          </div>
        </form>
      )}

      <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 dark:bg-slate-800/80 text-slate-600 dark:text-slate-300 border-b border-slate-200 dark:border-slate-800">
              <tr>
                <th className="px-4 py-3">Element</th>
                <th className="px-4 py-3">Type / Floor</th>
                <th className="px-4 py-3">Dimensions (m)</th>
                <th className="px-4 py-3 text-center">Count</th>
                <th className="px-4 py-3">Calculated Quantities &amp; WHY?</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {loading && (
                <tr><td colSpan={6} className="px-4 py-8 text-center text-slate-500">Loading elements...</td></tr>
              )}
              {!loading && filtered.length === 0 && (
                <tr><td colSpan={6} className="px-4 py-8 text-center text-slate-500">No building elements found.</td></tr>
              )}
              {filtered.map((el) => (
                <tr key={el.id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                  <td className="px-4 py-3">
                    <div className="font-semibold text-slate-900 dark:text-slate-100">{el.name}</div>
                    <div className="text-[11px] text-slate-500">{el.notes}</div>
                  </td>
                  <td className="px-4 py-3">
                    <span className="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 font-medium capitalize">
                      {el.element_type.replace(/_/g, ' ')}
                    </span>
                    <div className="text-[11px] text-slate-500 mt-1">{el.floor_level}</div>
                  </td>
                  <td className="px-4 py-3 font-mono text-[11px] text-slate-600 dark:text-slate-300">
                    L:{el.length_m} W:{el.width_m} H:{el.height_or_depth_m} T:{el.thickness_m}
                    {el.openings_area_sqm > 0 && <div className="text-amber-600">Ded: -{el.openings_area_sqm} m²</div>}
                  </td>
                  <td className="px-4 py-3 text-center font-mono font-semibold">{el.count}</td>
                  <td className="px-4 py-3 space-y-1">
                    {el.quantities.map((q) => (
                      <div key={q.id} className="flex items-center justify-between gap-2">
                        <span className="text-slate-700 dark:text-slate-300">
                          <span className="uppercase text-[10px] font-semibold text-slate-400 mr-1">{q.activity_type}:</span>
                          <span className="font-mono font-semibold">{fmtNum(q.net_quantity, 3)} {q.unit}</span>
                        </span>
                        <WhyButton traceId={q.trace_id} onOpen={onOpenTrace} />
                      </div>
                    ))}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <div className="inline-flex items-center gap-1">
                      <button onClick={() => startEdit(el)} className="p-1.5 rounded hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-600 cursor-pointer" title="Edit">
                        <Edit3 className="w-3.5 h-3.5" />
                      </button>
                      <button onClick={() => handleDelete(el.id)} className="p-1.5 rounded hover:bg-rose-50 dark:hover:bg-rose-950/40 text-rose-500 cursor-pointer" title="Delete">
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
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
