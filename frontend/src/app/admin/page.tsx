'use client';
import { useEffect, useState } from 'react';
import { Activity } from 'lucide-react';
import api, { errorMessage } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { useRequireAuth } from '@/lib/useRequireAuth';
import { timeAgo } from '@/lib/format';
import Spinner from '@/components/Spinner';

interface SourceHealth {
  source: string;
  label: string;
  enabled: boolean;
  status: 'success' | 'failed' | 'running' | 'never_run';
  jobs_found: number;
  jobs_added: number;
  jobs_updated: number;
  jobs_skipped: number;
  duration_seconds: number;
  error_message: string | null;
  fetch_date: string | null;
}

const STATUS: Record<string, string> = {
  success: 'bg-green-100 text-green-700',
  failed: 'bg-red-100 text-red-700',
  running: 'bg-yellow-100 text-yellow-800',
  never_run: 'bg-slate-100 text-slate-600',
};

export default function AdminPage() {
  const { ready } = useRequireAuth();
  const { user } = useAuth();
  const [health, setHealth] = useState<SourceHealth[] | null>(null);
  const [overview, setOverview] = useState<Record<string, number> | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!ready) return;
    Promise.all([api.get('/admin/scraper-health'), api.get('/admin/overview')])
      .then(([h, o]) => { setHealth(h.data.scrapers); setOverview(o.data); })
      .catch((err) => setError(errorMessage(err)));
  }, [ready]);

  if (ready && user && !user.is_admin) return <p className="text-center text-slate-500 py-20">Admins only.</p>;
  if (error) return <p className="text-center text-red-600 py-20">{error}</p>;
  if (!ready || !health || !overview) return <Spinner />;

  return (
    <div className="max-w-5xl mx-auto px-4 py-8">
      <div className="flex items-center gap-2 mb-6">
        <Activity className="w-5 h-5 text-green-600" />
        <h1 className="text-xl font-bold text-slate-900">Admin</h1>
      </div>
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-8">
        {[['Users', overview.users], ['Active jobs', overview.active_jobs], ['All jobs', overview.all_jobs], ['Live alerts', overview.alerts]].map(([label, value]) => (
          <div key={label} className="bg-white border border-slate-200 rounded-xl p-4">
            <div className="text-2xl font-bold text-slate-900">{value}</div>
            <div className="text-xs text-slate-500">{label}</div>
          </div>
        ))}
      </div>

      <h2 className="font-semibold text-slate-900 mb-3">Sources</h2>
      <div className="overflow-x-auto bg-white border border-slate-200 rounded-xl">
        <table className="w-full text-sm">
          <thead className="text-left text-xs text-slate-500 border-b border-slate-200">
            <tr>
              <th className="p-3">Source</th><th className="p-3">Last run</th><th className="p-3">Status</th>
              <th className="p-3 text-right">Found</th><th className="p-3 text-right">New</th>
              <th className="p-3 text-right">Updated</th><th className="p-3 text-right">Skipped</th>
            </tr>
          </thead>
          <tbody>
            {health.map((s) => (
              <tr key={s.source} className="border-b border-slate-100 last:border-0 align-top">
                <td className="p-3">
                  <div className="font-medium text-slate-900">{s.label}</div>
                  <div className="text-xs text-slate-400">{s.source}{!s.enabled && ' · off'}</div>
                  {s.error_message && <div className="text-xs text-red-600 mt-1 max-w-xs break-words">{s.error_message}</div>}
                </td>
                <td className="p-3 text-slate-500 whitespace-nowrap">{s.fetch_date ? timeAgo(s.fetch_date, true) : '—'}</td>
                <td className="p-3"><span className={`text-xs px-2 py-0.5 rounded-full ${STATUS[s.status]}`}>{s.status.replace('_', ' ')}</span></td>
                <td className="p-3 text-right">{s.jobs_found}</td>
                <td className="p-3 text-right">{s.jobs_added}</td>
                <td className="p-3 text-right">{s.jobs_updated ?? 0}</td>
                <td className="p-3 text-right">{s.jobs_skipped ?? 0}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
