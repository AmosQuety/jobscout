'use client';
import { useEffect, useState } from 'react';
import Link from 'next/link';
import { Bookmark } from 'lucide-react';
import api, { errorMessage } from '@/lib/api';
import JobCard from '@/components/JobCard';
import Spinner from '@/components/Spinner';
import { SavedJob } from '@/types';
import { useRequireAuth } from '@/lib/useRequireAuth';

export default function SavedJobsPage() {
  const { ready } = useRequireAuth();
  const [saved, setSaved] = useState<SavedJob[] | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!ready) return;
    api.get('/jobs/saved', { params: { per_page: 100 } })
      .then((r) => setSaved(r.data.saved_jobs || []))
      .catch((err) => setError(errorMessage(err)));
  }, [ready]);

  const handleUnsave = async (jobId: number) => {
    try {
      await api.delete(`/jobs/${jobId}/unsave`);
      setSaved((s) => s?.filter((j) => j.job_id !== jobId) ?? null);
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  const saveNote = async (jobId: number, notes: string) => {
    try {
      await api.put(`/jobs/${jobId}/save`, { notes });
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  if (!ready || saved === null) return error ? <p className="text-center text-red-600 py-20">{error}</p> : <Spinner />;

  return (
    <div className="max-w-3xl mx-auto px-4 py-8">
      <div className="flex items-center gap-2 mb-6">
        <Bookmark className="w-5 h-5 text-green-600" />
        <h1 className="text-xl font-bold text-slate-900">Saved jobs</h1>
        <span className="ml-1 text-sm text-slate-500">({saved.length})</span>
      </div>
      {error && <p className="text-sm text-red-600 mb-4" role="alert">{error}</p>}

      {saved.length === 0 ? (
        <div className="text-center py-16 text-slate-400">
          <Bookmark className="w-10 h-10 mx-auto mb-3 opacity-30" />
          <p className="font-medium">No saved jobs yet</p>
          <p className="text-sm mt-1">Tap the bookmark on any job to keep it here.</p>
          <Link href="/jobs" className="mt-4 inline-block text-sm text-green-600 hover:underline">Browse jobs →</Link>
        </div>
      ) : (
        <ul className="grid gap-3">
          {saved.map((s) => (
            <li key={s.id}>
              <JobCard job={s.job} isSaved onSave={handleUnsave} />
              <input
                defaultValue={s.notes ?? ''}
                placeholder="Add a note (e.g. deadline, who to contact)…"
                aria-label="Note"
                onBlur={(e) => { if (e.target.value !== (s.notes ?? '')) saveNote(s.job_id, e.target.value); }}
                className="mt-1 w-full text-xs bg-transparent border-b border-dashed border-slate-200 px-1 py-1 text-slate-600 outline-none focus:border-green-400"
              />
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
