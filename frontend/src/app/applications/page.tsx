'use client';
import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { ClipboardList, Loader2, ExternalLink } from 'lucide-react';
import api from '@/lib/api';
import { JobApplication } from '@/types';
import { useAuth } from '@/lib/auth';

const STATUS_STYLES: Record<string, string> = {
  applied:      'bg-blue-100 text-blue-700',
  interviewing: 'bg-yellow-100 text-yellow-700',
  accepted:     'bg-green-100 text-green-700',
  rejected:     'bg-red-100 text-red-700',
};

const STATUS_OPTIONS = ['applied', 'interviewing', 'accepted', 'rejected'];

function timeAgo(dateStr: string) {
  const diff = Date.now() - new Date(dateStr).getTime();
  const days = Math.floor(diff / 86400000);
  if (days === 0) return 'Today';
  if (days === 1) return 'Yesterday';
  if (days < 30) return `${days}d ago`;
  return `${Math.floor(days / 30)}mo ago`;
}

export default function ApplicationsPage() {
  const { isAuthenticated, loading: authLoading } = useAuth();
  const router = useRouter();
  const [apps, setApps] = useState<JobApplication[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (authLoading) return;
    if (!isAuthenticated) { router.push('/login'); return; }
    api.get('/jobs/applications').then(r => {
      setApps(r.data.applications || []);
    }).finally(() => setLoading(false));
  }, [isAuthenticated, authLoading, router]);

  const updateStatus = async (id: number, status: string) => {
    await api.put(`/jobs/applications/${id}`, { status });
    setApps(a => a.map(app => app.id === id ? { ...app, status: status as JobApplication['status'] } : app));
  };

  if (loading || authLoading) return (
    <div className="flex justify-center py-20"><Loader2 className="w-7 h-7 text-green-600 animate-spin" /></div>
  );

  const counts = STATUS_OPTIONS.reduce((acc, s) => {
    acc[s] = apps.filter(a => a.status === s).length;
    return acc;
  }, {} as Record<string, number>);

  return (
    <div className="max-w-3xl mx-auto px-4 py-8">
      <div className="flex items-center gap-2 mb-6">
        <ClipboardList className="w-5 h-5 text-green-600" />
        <h1 className="text-xl font-bold text-slate-900">My Applications</h1>
        <span className="ml-1 text-sm text-slate-500">({apps.length})</span>
      </div>

      {/* Status summary */}
      {apps.length > 0 && (
        <div className="grid grid-cols-4 gap-2 mb-6">
          {STATUS_OPTIONS.map(s => (
            <div key={s} className={`rounded-xl p-3 text-center ${STATUS_STYLES[s]}`}>
              <div className="text-lg font-bold">{counts[s]}</div>
              <div className="text-xs capitalize mt-0.5">{s}</div>
            </div>
          ))}
        </div>
      )}

      {apps.length === 0 ? (
        <div className="text-center py-16 text-slate-400">
          <ClipboardList className="w-10 h-10 mx-auto mb-3 opacity-30" />
          <p className="font-medium">No applications tracked yet</p>
          <p className="text-sm mt-1">Click &quot;Apply Now&quot; on any job to start tracking.</p>
          <Link href="/jobs" className="mt-4 inline-block text-sm text-green-600 hover:underline">Browse jobs →</Link>
        </div>
      ) : (
        <div className="grid gap-3">
          {apps.map(app => (
            <div key={app.id} className="bg-white rounded-xl border border-slate-200 p-4">
              <div className="flex items-start justify-between gap-3">
                <div className="flex-1 min-w-0">
                  <Link href={`/jobs/${app.job_id}`} className="font-semibold text-slate-900 hover:text-green-700 transition-colors line-clamp-1">
                    {app.job?.title || 'Unknown Job'}
                  </Link>
                  <p className="text-sm text-slate-500 mt-0.5">{app.job?.company} · {app.job?.location}</p>
                  <p className="text-xs text-slate-400 mt-1">Applied {timeAgo(app.applied_date)}</p>
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  <select
                    value={app.status}
                    onChange={e => updateStatus(app.id, e.target.value)}
                    className={`text-xs font-medium px-2.5 py-1.5 rounded-lg border-0 outline-none cursor-pointer ${STATUS_STYLES[app.status]}`}
                  >
                    {STATUS_OPTIONS.map(s => (
                      <option key={s} value={s} className="bg-white text-slate-900">{s.charAt(0).toUpperCase() + s.slice(1)}</option>
                    ))}
                  </select>
                  {app.job?.link && (
                    <a href={app.job.link} target="_blank" rel="noopener noreferrer" className="p-1.5 text-slate-400 hover:text-blue-600 rounded-lg hover:bg-blue-50 transition-colors">
                      <ExternalLink className="w-3.5 h-3.5" />
                    </a>
                  )}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
