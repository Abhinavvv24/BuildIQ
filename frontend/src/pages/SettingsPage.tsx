import React, { useEffect, useState } from 'react';
import { Save, Database } from 'lucide-react';
import { api } from '../api/client';

export const SettingsPage: React.FC = () => {
  const [settings, setSettings] = useState<Record<string, string>>({});
  const [env, setEnv] = useState('development');
  const [backups, setBackups] = useState<string[]>([]);
  const [msg, setMsg] = useState<string | null>(null);

  const load = async () => {
    const res = await api.get<{ settings: Record<string, string>; environment: string; backups: string[] }>('/api/settings');
    setSettings(res.settings);
    setEnv(res.environment);
    setBackups(res.backups);
  };

  useEffect(() => {
    load();
  }, []);

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    await api.put('/api/settings', { settings });
    setMsg('Settings saved successfully.');
    await load();
  };

  const createBackup = async () => {
    const res = await api.post<{ created: boolean; filename?: string; message?: string }>('/api/settings/backup');
    setMsg(res.created ? `Created database backup: ${res.filename}` : res.message || 'Backup skipped');
    await load();
  };

  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <h1 className="text-xl font-bold text-slate-900 dark:text-slate-50">Platform Settings &amp; Reliability</h1>
        <p className="text-xs text-slate-500 dark:text-slate-400">
          Environment: <span className="font-mono font-semibold">{env}</span> • Configure workspace metadata and create SQLite database backups.
        </p>
      </div>

      {msg && <div className="p-3 rounded-lg bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300 text-xs">{msg}</div>}

      <form onSubmit={save} className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-4 text-xs">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <label className="space-y-1">
            <span className="font-medium">Organization / Practice Name</span>
            <input value={settings.organization_name || ''} onChange={(e) => setSettings({ ...settings, organization_name: e.target.value })} className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800" />
          </label>
          <label className="space-y-1">
            <span className="font-medium">Default Currency Code</span>
            <input value={settings.default_currency || ''} onChange={(e) => setSettings({ ...settings, default_currency: e.target.value })} className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800" />
          </label>
          <label className="space-y-1">
            <span className="font-medium">Currency Symbol</span>
            <input value={settings.currency_symbol || ''} onChange={(e) => setSettings({ ...settings, currency_symbol: e.target.value })} className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800" />
          </label>
          <label className="space-y-1">
            <span className="font-medium">Measurement System</span>
            <input value={settings.measurement_system || ''} onChange={(e) => setSettings({ ...settings, measurement_system: e.target.value })} className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800" />
          </label>
        </div>
        <label className="block space-y-1">
          <span className="font-medium">Engineering &amp; Market Rate Disclaimer</span>
          <textarea rows={2} value={settings.engineering_disclaimer || ''} onChange={(e) => setSettings({ ...settings, engineering_disclaimer: e.target.value })} className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800" />
        </label>
        <button type="submit" className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-white font-semibold cursor-pointer">
          <Save className="w-3.5 h-3.5" /> Save Settings
        </button>
      </form>

      <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-3">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-sm font-semibold">Database Backup</h2>
            <p className="text-xs text-slate-500">Creates a point-in-time SQLite snapshot in <code>backend/backups/</code>.</p>
          </div>
          <button onClick={createBackup} className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-slate-900 dark:bg-blue-600 text-white text-xs font-semibold cursor-pointer">
            <Database className="w-3.5 h-3.5" /> Create Backup Now
          </button>
        </div>
        {backups.length > 0 && (
          <div className="text-xs space-y-1 pt-2 border-t border-slate-200 dark:border-slate-800">
            <div className="font-medium text-slate-500">Recent Backups:</div>
            {backups.map((b) => (
              <div key={b} className="font-mono text-[11px] text-slate-600 dark:text-slate-300">{b}</div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
