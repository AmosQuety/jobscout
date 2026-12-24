'use client';
import { useCallback, useEffect, useState } from 'react';
import Link from 'next/link';
import { Bell, BellOff, Search, Trash2 } from 'lucide-react';
import api, { errorMessage } from '@/lib/api';
import { AlertFrequency, JobAlert } from '@/types';
import { useRequireAuth } from '@/lib/useRequireAuth';
import { describeFilters, formatDate } from '@/lib/format';
import Spinner from '@/components/Spinner';

function searchLink(alert: JobAlert) {
  const qs = new URLSearchParams();
  Object.entries(alert.filters).forEach(([k, v]) => {
    if (v === true) qs.set(k, 'true');
    else if (v) qs.set(k, String(v));
  });
  return `/jobs${qs.toString() ? `?${qs}` : ''}`;
}

export default function AlertsPage() {
  const { ready } = useRequireAuth();
  const [alerts, setAlerts] = useState<JobAlert[] | null>(null);
  const [error, setError] = useState('');

  const load = useCallback(() => {
    api.get('/alerts').then((r) => setAlerts(r.data.alerts)).catch((err) => setError(errorMessage(err)));
  }, []);

  useEffect(() => {
    if (ready) load();
  }, [ready, load]);

  const update = async (alert: JobAlert, frequency: AlertFrequency) => {
    setAlerts((list) => list?.map((a) => (a.id === alert.id ? { ...a, frequency } : a)) ?? null);
    try {
      await api.put(`/alerts/${alert.id}`, { frequency });
    } catch (err) {
      setError(errorMessage(err));
      load();
    }
  };

  const rename = async (alert: JobAlert, name: string) => {
    if (!name.trim() || name === alert.name) return;
    try {
      await api.put(`/alerts/${alert.id}`, { name: name.trim() });
      setAlerts((list) => list?.map((a) => (a.id === alert.id ? { ...a, name: name.trim() } : a)) ?? null);
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  const remove = async (alert: JobAlert) => {
    if (!window.confirm(`Delete the alert "${alert.name}"?`)) return;
    try {
      await api.delete(`/alerts/${alert.id}`);
      setAlerts((list) => list?.filter((a) => a.id !== alert.id) ?? null);
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  if (!ready || alerts === null) return error ? <p className="text-center text-red-600 py-20">{error}</p> : <Spinner />;

  return (
    <div className="max-w-3xl mx-auto px-4 py-8">
      <div className="flex items-center gap-2 mb-2">
        <Bell className="w-5 h-5 text-green-600" />
        <h1 className="text-xl font-bold text-slate-900">Job alerts</h1>
      </div>
      <p className="text-sm text-slate-500 mb-6">
        We email you when new jobs match a saved search. To add one, search on the{' '}
        <Link href="/jobs" className="text-green-700 underline">jobs page</Link> and tap “Email me new jobs like these”.
      </p>
      {error && <p className="text-sm text-red-600 mb-4" role="alert">{error}</p>}

      {alerts.length === 0 ? (
        <div className="text-center py-16 text-slate-400">
          <BellOff className="w-10 h-10 mx-auto mb-3 opacity-30" />
          <p className="font-medium">No alerts yet</p>
          <Link href="/jobs" className="mt-3 inline-block text-sm text-green-600 hover:underline">Search jobs to create one →</Link>
        </div>
      ) : (
        <ul className="grid gap-3">
          {alerts.map((alert) => (
            <li key={alert.id} className="bg-white rounded-xl border border-slate-200 p-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0 flex-1">
                  <input
                    defaultValue={alert.name}
                    aria-label="Alert name"
                    onBlur={(e) => rename(alert, e.target.value)}
                    className="font-semibold text-slate-900 w-full bg-transparent outline-none focus:border-b focus:border-green-400"
                  />
                  <div className="flex flex-wrap gap-1.5 mt-2">
                    {describeFilters(alert.filters).map((chip) => (
                      <span key={chip} className="text-xs bg-slate-100 text-slate-600 px-2 py-0.5 rounded-full">{chip}</span>
                    ))}
                    {describeFilters(alert.filters).length === 0 && (
                      <span className="text-xs bg-slate-100 text-slate-600 px-2 py-0.5 rounded-full">All new jobs</span>
                    )}
                  </div>
                  <p className="text-xs text-slate-400 mt-2">
                    {alert.matching_jobs ?? 0} open jobs match now
                    {alert.last_sent_at ? ` · last checked ${formatDate(alert.last_sent_at)}` : ''}
                  </p>
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  <select
                    aria-label="How often"
                    value={alert.frequency}
                    onChange={(e) => update(alert, e.target.value as AlertFrequency)}
                    className="text-sm border border-slate-200 rounded-lg px-2 py-1.5 text-slate-700 bg-white"
                  >
                    <option value="daily">Daily email</option>
                    <option value="weekly">Weekly email</option>
                    <option value="off">Paused</option>
                  </select>
                  <Link href={searchLink(alert)} className="p-2 text-slate-400 hover:text-green-700 rounded-lg hover:bg-green-50" aria-label="Run this search">
                    <Search className="w-4 h-4" />
                  </Link>
                  <button onClick={() => remove(alert)} className="p-2 text-slate-400 hover:text-red-600 rounded-lg hover:bg-red-50" aria-label="Delete alert">
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
