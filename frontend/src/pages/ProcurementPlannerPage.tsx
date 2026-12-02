import React, { useEffect, useState } from 'react';
import { RefreshCw, Save, Truck } from 'lucide-react';
import { api, fmtCurrency, fmtNum } from '../api/client';
import { MetricCard } from '../components/MetricCard';
import type { ProcurementItem } from '../types';

interface Props {
  projectId: number | null;
}

export const ProcurementPlannerPage: React.FC<Props> = ({ projectId }) => {
  const [items, setItems] = useState<ProcurementItem[]>([]);
  const [totalCost, setTotalCost] = useState(0);
  const [busy, setBusy] = useState(false);

  const load = async () => {
    if (!projectId) return;
    setBusy(true);
    try {
      const res = await api.get<{ total_estimated_purchase_cost: number; items: ProcurementItem[] }>(`/api/projects/${projectId}/procurement`);
      setItems(res.items);
      setTotalCost(res.total_estimated_purchase_cost);
    } finally {
      setBusy(false);
    }
  };

  useEffect(() => {
    load();
  }, [projectId]);

  const updateStock = async (item: ProcurementItem, qty: number) => {
    if (!projectId) return;
    await api.put(`/api/projects/${projectId}/stock`, {
      material_code: item.material_code,
      material_name: item.material_name,
      available_quantity: Math.max(0, qty),
      unit: item.unit,
      warehouse_location: 'Site Store',
    });
    await load();
  };

  const updateOrder = async (id: number, patch: Partial<ProcurementItem>) => {
    await api.put(`/api/procurement/${id}`, patch);
    await load();
  };

  if (!projectId) return <div className="text-sm text-slate-500">Select a project first.</div>;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-slate-50">Procurement &amp; Stock Planner</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Net purchase quantities = max(0, Wastage-Adjusted Requirement − Site Stock). Negative purchase orders are strictly prevented.
          </p>
        </div>
        <button
          onClick={load}
          disabled={busy}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-blue-600 hover:bg-blue-700 text-white cursor-pointer"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${busy ? 'animate-spin' : ''}`} /> Sync Requirements
        </button>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <MetricCard title="Total Net Purchase Estimate" value={fmtCurrency(totalCost)} icon={<Truck className="w-5 h-5" />} accent="blue" />
        <MetricCard title="Materials Tracked" value={items.length} subtitle="Synced from Material Calculator" accent="slate" />
        <MetricCard
          title="Ordered / Delivered"
          value={items.filter((i) => i.status === 'ordered' || i.status === 'delivered').length}
          subtitle="Active procurement lines"
          accent="emerald"
        />
      </div>

      <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 dark:bg-slate-800/80 border-b border-slate-200 dark:border-slate-800">
              <tr>
                <th className="px-3 py-3">Material</th>
                <th className="px-3 py-3 text-right">Req (incl. Wastage)</th>
                <th className="px-3 py-3 text-right">Available Stock</th>
                <th className="px-3 py-3 text-right">Net to Purchase</th>
                <th className="px-3 py-3 text-right">Unit Price</th>
                <th className="px-3 py-3 text-right">Est. Cost</th>
                <th className="px-3 py-3">Supplier</th>
                <th className="px-3 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {items.map((item) => (
                <ProcurementRow key={item.id} item={item} onSaveStock={updateStock} onSaveOrder={updateOrder} />
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};

const ProcurementRow: React.FC<{
  item: ProcurementItem;
  onSaveStock: (item: ProcurementItem, qty: number) => void;
  onSaveOrder: (id: number, patch: Partial<ProcurementItem>) => void;
}> = ({ item, onSaveStock, onSaveOrder }) => {
  const [stock, setStock] = useState(item.available_stock);
  const [price, setPrice] = useState(item.unit_price);
  const [supplier, setSupplier] = useState(item.supplier_name);
  const [status, setStatus] = useState(item.status);

  useEffect(() => {
    setStock(item.available_stock);
    setPrice(item.unit_price);
    setSupplier(item.supplier_name);
    setStatus(item.status);
  }, [item]);

  return (
    <tr className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
      <td className="px-3 py-2.5 font-semibold">
        {item.material_name}
        <div className="text-[11px] font-mono text-slate-400">{item.unit}</div>
      </td>
      <td className="px-3 py-2.5 text-right font-mono">{fmtNum(item.wastage_adjusted_qty)}</td>
      <td className="px-3 py-2.5 text-right">
        <div className="inline-flex items-center gap-1">
          <input
            type="number"
            min={0}
            step="0.5"
            value={stock}
            onChange={(e) => setStock(Number(e.target.value))}
            className="w-20 px-2 py-1 text-right font-mono rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800"
          />
          <button onClick={() => onSaveStock(item, stock)} className="p-1 rounded bg-slate-100 dark:bg-slate-800 hover:bg-blue-600 hover:text-white cursor-pointer" title="Save stock">
            <Save className="w-3 h-3" />
          </button>
        </div>
      </td>
      <td className="px-3 py-2.5 text-right font-mono font-bold text-blue-600 dark:text-blue-400">
        {fmtNum(item.net_to_purchase)} {item.unit}
      </td>
      <td className="px-3 py-2.5 text-right">
        <input
          type="number"
          min={0}
          step="1"
          value={price}
          onChange={(e) => setPrice(Number(e.target.value))}
          onBlur={() => price !== item.unit_price && onSaveOrder(item.id, { unit_price: price })}
          className="w-20 px-2 py-1 text-right font-mono rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800"
        />
      </td>
      <td className="px-3 py-2.5 text-right font-mono font-semibold">{fmtCurrency(item.estimated_cost)}</td>
      <td className="px-3 py-2.5">
        <input
          value={supplier}
          onChange={(e) => setSupplier(e.target.value)}
          onBlur={() => supplier !== item.supplier_name && onSaveOrder(item.id, { supplier_name: supplier })}
          placeholder="Supplier name"
          className="w-32 px-2 py-1 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800"
        />
      </td>
      <td className="px-3 py-2.5">
        <select
          value={status}
          onChange={(e) => {
            setStatus(e.target.value);
            onSaveOrder(item.id, { status: e.target.value });
          }}
          className="px-2 py-1 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800"
        >
          <option value="planned">Planned</option>
          <option value="ordered">Ordered</option>
          <option value="partial">Partial</option>
          <option value="delivered">Delivered</option>
        </select>
      </td>
    </tr>
  );
};
