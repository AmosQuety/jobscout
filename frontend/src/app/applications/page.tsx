'use client';
import { useEffect, useMemo, useState } from 'react';
import Link from 'next/link';
import { ClipboardList, ExternalLink, StickyNote, Trash2 } from 'lucide-react';
import api, { errorMessage } from '@/lib/api';
import { ApplicationStatus, JobApplication } from '@/types';
import { useRequireAuth } from '@/lib/useRequireAuth';
import { APPLICATION_STATUSES, capitalize, STATUS_STYLES, timeAgo } from '@/lib/format';
import Spinner from '@/components/Spinner';

export default function ApplicationsPage() {
  const { ready } = useRequireAuth();
  const [apps, setApps] = useState<JobApplication[] | null>(null);
  const [filter, setFilter] = useState<string>('');
  const [error, setError] = useState('');
  const [openNotes, setOpenNotes] = useState<number | null>(null);

  useEffect(() => {
    if (!ready) return;
    api.get('/jobs/applications', { params: { per_page: 100 } })
      .then((r) => setApps(r.data.applications || []))
      .catch((err) => setError(errorMessage(err)));
  }, [ready]);

  const counts = useMemo(() => {
    const c: Record<string, number> = {};
    (apps ?? []).forEach((a) => { c[a.status] = (c[a.status] ?? 0) + 1; });
    return c;
  }, [apps]);

  const patch = async (app: JobApplication, changes: Partial<Pick<JobApplication, 'status' | 'notes'>>) => {
    const before = apps;
    setApps((list) => list?.map((a) => (a.id === app.id ? { ...a, ...changes } : a)) ?? null);
    try {
      await api.put(`/jobs/applications/${app.id}`, changes);
    } catch (err) {
      setApps(before);
      setError(errorMessage(err));
    }
  };

  const remove = async (app: JobApplication) => {
    if (!window.confirm('Remove this job from your tracker?')) return;
    try {
      await api.delete(`/jobs/applications/${app.id}`);
      setApps((list) => list?.filter((a) => a.id !== app.id) ?? null);
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  if (!ready || apps === null) return error ? <p className="text-center text-red-600 py-20">{error}</p> : <Spinner />;

  const shown = filter ? apps.filter((a) => a.status === filter) : apps;
  const summary = APPLICATION_STATUSES.filter((s) => counts[s]);

  return (
    <div className="max-w-3xl mx-auto px-4 py-8">
      <div className="flex items-center gap-2 mb-6">
        <ClipboardList className="w-5 h-5 text-green-600" />
        <h1 className="text-xl font-bold text-slate-900">My applications</h1>
        <span className="ml-1 text-sm text-slate-500">({apps.length})</span>
      </div>
      {error && <p className="text-sm text-red-600 mb-4" role="alert">{error}</p>}

      {summary.length > 0 && (
        <div className="flex flex-wrap gap-2 mb-6">
          <button onClick={() => setFilter('')} className={`text-xs px-3 py-1.5 rounded-full border ${!filter ? 'bg-slate-900 text-white border-slate-900' : 'bg-white border-slate-200 text-slate-600'}`}>
            All {apps.length}
          </button>
          {summary.map((s) => (
            <button key={s} onClick={() => setFilter(filter === s ? '' : s)}
              className={`text-xs px-3 py-1.5 rounded-full border ${filter === s ? 'ring-2 ring-offset-1 ring-slate-400' : ''} ${STATUS_STYLES[s]} border-transparent`}>
              {capitalize(s)} {counts[s]}
            </button>
          ))}
        </div>
      )}

      {apps.length === 0 ? (
        <div className="text-center py-16 text-slate-400">
          <ClipboardList className="w-10 h-10 mx-auto mb-3 opacity-30" />
          <p className="font-medium">No applications tracked yet</p>
          <p className="text-sm mt-1">After applying, tap &quot;I applied&quot; on the job page to track it here.</p>
          <Link href="/jobs" className="mt-4 inline-block text-sm text-green-600 hover:underline">Browse jobs →</Link>
        </div>
      ) : (
        <ul className="grid gap-3">
          {shown.map((app) => (
            <li key={app.id} className="bg-white rounded-xl border border-slate-200 p-4">
              <div className="flex items-start justify-between gap-3">
                <div className="flex-1 min-w-0">
                  <Link href={`/jobs/${app.job_id}`} className="font-semibold text-slate-900 hover:text-green-700 transition-colors line-clamp-1">
                    {app.job?.title || 'Job no longer listed'}
                  </Link>
                  <p className="text-sm text-slate-500 mt-0.5">{[app.job?.company, app.job?.location].filter(Boolean).join(' · ')}</p>
                  <p className="text-xs text-slate-400 mt-1">Applied {timeAgo(app.applied_date).toLowerCase()} · updated {timeAgo(app.updated_at).toLowerCase()}</p>
                </div>
                <div className="flex items-center gap-1 shrink-0">
                  <select
                    aria-label="Application status"
                    value={app.status}
                    onChange={(e) => patch(app, { status: e.target.value as ApplicationStatus })}
                    className={`text-xs font-medium px-2.5 py-1.5 rounded-lg border-0 outline-none cursor-pointer ${STATUS_STYLES[app.status]}`}
                  >
                    {APPLICATION_STATUSES.map((s) => <option key={s} value={s} className="bg-white text-slate-900">{capitalize(s)}</option>)}
                  </select>
                  <button onClick={() => setOpenNotes(openNotes === app.id ? null : app.id)} aria-label="Notes"
                    className={`p-1.5 rounded-lg hover:bg-amber-50 ${app.notes ? 'text-amber-600' : 'text-slate-400'}`}>
                    <StickyNote className="w-3.5 h-3.5" />
                  </button>
                  {app.job?.link && (
                    <a href={app.job.link} target="_blank" rel="noopener noreferrer nofollow" aria-label="Open listing"
                      className="p-1.5 text-slate-400 hover:text-blue-600 rounded-lg hover:bg-blue-50 transition-colors">
                      <ExternalLink className="w-3.5 h-3.5" />
                    </a>
                  )}
                  <button onClick={() => remove(app)} aria-label="Remove" className="p-1.5 text-slate-400 hover:text-red-600 rounded-lg hover:bg-red-50">
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
              {openNotes === app.id && (
                <textarea
                  defaultValue={app.notes ?? ''}
                  placeholder="Interview dates, contacts, what you sent…"
                  onBlur={(e) => { if (e.target.value !== (app.notes ?? '')) patch(app, { notes: e.target.value }); }}
                  className="mt-3 w-full text-sm border border-slate-200 rounded-lg p-2 text-slate-700 outline-none focus:border-green-400"
                  rows={3}
                />
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
