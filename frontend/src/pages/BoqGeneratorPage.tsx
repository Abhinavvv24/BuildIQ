import React, { useEffect, useState } from 'react';
import { RefreshCw, Plus, Trash2, Edit3, Search, Check } from 'lucide-react';
import { api, fmtCurrency, fmtNum } from '../api/client';
import { WhyButton } from '../components/WhyButton';
import type { BOQItem } from '../types';

interface Props {
  projectId: number | null;
  onOpenTrace: (traceId: number) => void;
  onProjectChanged: () => void;
}

export const BoqGeneratorPage: React.FC<Props> = ({ projectId, onOpenTrace, onProjectChanged }) => {
  const [items, setItems] = useState<BOQItem[]>([]);
  const [subtotals, setSubtotals] = useState<Array<{ category: string; subtotal: number }>>([]);
  const [grandTotal, setGrandTotal] = useState(0);
  const [category, setCategory] = useState('All');
  const [search, setSearch] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [showCustom, setShowCustom] = useState(false);
  const [customForm, setCustomForm] = useState({ category: 'Other', description: '', quantity: 1, unit: 'ls', rate: 5000, material_details: '' });
  const [editingId, setEditingId] = useState<number | null>(null);
  const [editQty, setEditQty] = useState(0);
  const [editRate, setEditRate] = useState(0);
  const [editDesc, setEditDesc] = useState('');

  const load = async () => {
    if (!projectId) return;
    setBusy(true);
    try {
      const qs = new URLSearchParams();
      if (category !== 'All') qs.set('category', category);
      if (search.trim()) qs.set('search', search.trim());
      const res = await api.get<{ items: BOQItem[]; category_subtotals: typeof subtotals; grand_total: number }>(
        `/api/projects/${projectId}/boq?${qs.toString()}`
      );
      setItems(res.items);
      setSubtotals(res.category_subtotals);
      setGrandTotal(res.grand_total);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Failed to load BOQ');
    } finally {
      setBusy(false);
    }
  };

  useEffect(() => {
    load();
  }, [projectId, category]);

  const regenerate = async () => {
    if (!projectId) return;
    setBusy(true);
    await api.post(`/api/projects/${projectId}/boq/generate`);
    await load();
    onProjectChanged();
  };

  const addCustom = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!projectId) return;
    setError(null);
    try {
      await api.post(`/api/projects/${projectId}/boq/items`, customForm);
      setShowCustom(false);
      setCustomForm({ category: 'Other', description: '', quantity: 1, unit: 'ls', rate: 5000, material_details: '' });
      await load();
      onProjectChanged();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to add custom item');
    }
  };

  const saveEdit = async (id: number) => {
    await api.put(`/api/boq/items/${id}`, {
      description: editDesc,
      quantity: editQty,
      rate: editRate,
      reason: 'Inline BOQ edit by user',
    });
    setEditingId(null);
    await load();
    onProjectChanged();
  };

  const removeItem = async (id: number) => {
    await api.del(`/api/boq/items/${id}`);
    await load();
    onProjectChanged();
  };

  if (!projectId) return <div className="text-sm text-slate-500">Select a project first.</div>;

  const categories = ['All', ...subtotals.map((s) => s.category)];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-slate-50">Automated BOQ Generator</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Bill of Quantities linked directly to source element calculations. Prevents duplicate entries and audits manual edits.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => setShowCustom(!showCustom)}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 cursor-pointer"
          >
            <Plus className="w-3.5 h-3.5" /> Add Custom Item
          </button>
          <button
            onClick={regenerate}
            disabled={busy}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-blue-600 hover:bg-blue-700 text-white cursor-pointer"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${busy ? 'animate-spin' : ''}`} /> Regenerate BOQ
          </button>
        </div>
      </div>

      {error && <div className="p-3 rounded-lg bg-red-50 dark:bg-red-950/40 text-red-700 dark:text-red-300 text-xs">{error}</div>}

      {showCustom && (
        <form onSubmit={addCustom} className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 grid grid-cols-1 sm:grid-cols-6 gap-3 text-xs items-end">
          <label className="space-y-1">
            <span className="font-medium">Category</span>
            <input value={customForm.category} onChange={(e) => setCustomForm({ ...customForm, category: e.target.value })} className="w-full px-2.5 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800" />
          </label>
          <label className="space-y-1 sm:col-span-2">
            <span className="font-medium">Description *</span>
            <input required value={customForm.description} onChange={(e) => setCustomForm({ ...customForm, description: e.target.value })} className="w-full px-2.5 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800" placeholder="e.g. Anti-termite soil treatment" />
          </label>
          <label className="space-y-1">
            <span className="font-medium">Qty</span>
            <input type="number" step="0.01" min={0} value={customForm.quantity} onChange={(e) => setCustomForm({ ...customForm, quantity: Number(e.target.value) })} className="w-full px-2.5 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800" />
          </label>
          <label className="space-y-1">
            <span className="font-medium">Unit &amp; Rate</span>
            <div className="flex gap-1">
              <input value={customForm.unit} onChange={(e) => setCustomForm({ ...customForm, unit: e.target.value })} className="w-16 px-2 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800" />
              <input type="number" step="0.01" min={0} value={customForm.rate} onChange={(e) => setCustomForm({ ...customForm, rate: Number(e.target.value) })} className="w-full px-2 py-1.5 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800" />
            </div>
          </label>
          <button type="submit" className="px-3 py-2 rounded-lg bg-blue-600 text-white font-semibold cursor-pointer">Add Item</button>
        </form>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-1.5">
          {categories.map((cat) => (
            <button
              key={cat}
              onClick={() => setCategory(cat)}
              className={`px-2.5 py-1 rounded-full text-xs font-medium cursor-pointer ${
                category === cat
                  ? 'bg-blue-600 text-white'
                  : 'bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-slate-600 dark:text-slate-300'
              }`}
            >
              {cat}
            </button>
          ))}
        </div>
        <div className="flex items-center gap-1.5">
          <div className="relative">
            <Search className="w-3.5 h-3.5 absolute left-2.5 top-2 text-slate-400" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && load()}
              placeholder="Search BOQ..."
              className="pl-8 pr-3 py-1.5 text-xs rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900"
            />
          </div>
          <button onClick={load} className="px-2.5 py-1.5 text-xs rounded-lg border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 cursor-pointer">
            Search
          </button>
        </div>
      </div>

      <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 dark:bg-slate-800/80 text-slate-600 dark:text-slate-300 border-b border-slate-200 dark:border-slate-800">
              <tr>
                <th className="px-4 py-3">Item</th>
                <th className="px-4 py-3">Category</th>
                <th className="px-4 py-3">Description &amp; Reference</th>
                <th className="px-4 py-3 text-right">Quantity</th>
                <th className="px-4 py-3 text-center">Unit</th>
                <th className="px-4 py-3 text-right">Rate</th>
                <th className="px-4 py-3 text-right">Amount</th>
                <th className="px-4 py-3 text-right">WHY? / Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {items.map((b) => {
                const isEdit = editingId === b.id;
                return (
                  <tr key={b.id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                    <td className="px-4 py-3 font-mono font-semibold">{b.item_no}</td>
                    <td className="px-4 py-3">
                      <span className="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 font-medium">{b.category}</span>
                    </td>
                    <td className="px-4 py-3 max-w-md">
                      {isEdit ? (
                        <input value={editDesc} onChange={(e) => setEditDesc(e.target.value)} className="w-full px-2 py-1 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800" />
                      ) : (
                        <>
                          <div className="font-medium text-slate-900 dark:text-slate-100">{b.description}</div>
                          <div className="text-[11px] text-slate-500">
                            {b.material_details} • {b.calculation_reference}
                            {b.is_quantity_overridden && <span className="ml-1 text-amber-600 font-semibold">(Edited)</span>}
                          </div>
                        </>
                      )}
                    </td>
                    <td className="px-4 py-3 text-right font-mono">
                      {isEdit ? (
                        <input type="number" step="0.001" value={editQty} onChange={(e) => setEditQty(Number(e.target.value))} className="w-24 px-2 py-1 text-right rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800" />
                      ) : (
                        fmtNum(b.quantity, 3)
                      )}
                    </td>
                    <td className="px-4 py-3 text-center font-mono">{b.unit}</td>
                    <td className="px-4 py-3 text-right font-mono">
                      {isEdit ? (
                        <input type="number" step="0.01" value={editRate} onChange={(e) => setEditRate(Number(e.target.value))} className="w-24 px-2 py-1 text-right rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800" />
                      ) : (
                        fmtCurrency(b.rate)
                      )}
                    </td>
                    <td className="px-4 py-3 text-right font-mono font-bold text-slate-900 dark:text-slate-100">
                      {fmtCurrency(b.amount)}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex items-center gap-1.5">
                        <WhyButton traceId={b.trace_id} onOpen={onOpenTrace} />
                        {isEdit ? (
                          <button onClick={() => saveEdit(b.id)} className="p-1.5 rounded bg-emerald-600 text-white cursor-pointer" title="Save">
                            <Check className="w-3.5 h-3.5" />
                          </button>
                        ) : (
                          <button
                            onClick={() => {
                              setEditingId(b.id);
                              setEditDesc(b.description);
                              setEditQty(b.quantity);
                              setEditRate(b.rate);
                            }}
                            className="p-1.5 rounded hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-500 cursor-pointer"
                            title="Edit BOQ line"
                          >
                            <Edit3 className="w-3.5 h-3.5" />
                          </button>
                        )}
                        <button onClick={() => removeItem(b.id)} className="p-1.5 rounded hover:bg-rose-50 dark:hover:bg-rose-950/40 text-rose-500 cursor-pointer" title="Delete">
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
            <tfoot className="bg-slate-50 dark:bg-slate-800/80 border-t border-slate-200 dark:border-slate-800 font-bold text-xs">
              <tr>
                <td colSpan={6} className="px-4 py-3 text-right uppercase tracking-wider text-slate-600 dark:text-slate-300">
                  BOQ Direct Grand Total
                </td>
                <td className="px-4 py-3 text-right font-mono text-sm text-blue-600 dark:text-blue-400">
                  {fmtCurrency(grandTotal)}
                </td>
                <td />
              </tr>
            </tfoot>
          </table>
        </div>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-6 gap-3">
        {subtotals.map((s) => (
          <div key={s.category} className="p-3 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
            <div className="text-[11px] text-slate-500">{s.category}</div>
            <div className="text-sm font-bold font-mono mt-0.5">{fmtCurrency(s.subtotal)}</div>
          </div>
        ))}
      </div>
    </div>
  );
};
