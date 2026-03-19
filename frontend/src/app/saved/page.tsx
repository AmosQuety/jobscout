'use client';
import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { Bookmark, Loader2 } from 'lucide-react';
import api from '@/lib/api';
import JobCard from '@/components/JobCard';
import { SavedJob } from '@/types';
import { useAuth } from '@/lib/auth';

export default function SavedJobsPage() {
  const { isAuthenticated, loading: authLoading } = useAuth();
  const router = useRouter();
  const [saved, setSaved] = useState<SavedJob[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (authLoading) return;
    if (!isAuthenticated) { router.push('/login'); return; }
    api.get('/jobs/saved').then(r => {
      setSaved(r.data.saved_jobs || []);
    }).finally(() => setLoading(false));
  }, [isAuthenticated, authLoading, router]);

  const handleUnsave = async (jobId: number) => {
    await api.delete(`/jobs/${jobId}/unsave`);
    setSaved(s => s.filter(j => j.job_id !== jobId));
  };

  if (loading || authLoading) return (
    <div className="flex justify-center py-20"><Loader2 className="w-7 h-7 text-green-600 animate-spin" /></div>
  );

  return (
    <div className="max-w-3xl mx-auto px-4 py-8">
      <div className="flex items-center gap-2 mb-6">
        <Bookmark className="w-5 h-5 text-green-600" />
        <h1 className="text-xl font-bold text-slate-900">Saved Jobs</h1>
        <span className="ml-1 text-sm text-slate-500">({saved.length})</span>
      </div>

      {saved.length === 0 ? (
        <div className="text-center py-16 text-slate-400">
          <Bookmark className="w-10 h-10 mx-auto mb-3 opacity-30" />
          <p className="font-medium">No saved jobs yet</p>
          <p className="text-sm mt-1">Click the bookmark icon on any job to save it here.</p>
        </div>
      ) : (
        <div className="grid gap-3">
          {saved.map(s => (
            <div key={s.id} className="relative">
              <JobCard job={s.job} isSaved={true} onSave={handleUnsave} />
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
