'use client';
import { useEffect, useState } from 'react';
import { useParams, useRouter } from 'next/navigation';
import Link from 'next/link';
import { ArrowLeft, MapPin, Clock, Bookmark, BookmarkCheck, ExternalLink, Building2, Loader2 } from 'lucide-react';
import api from '@/lib/api';
import { Job } from '@/types';
import { useAuth } from '@/lib/auth';

const SOURCE_LABELS: Record<string, string> = {
  brightermonday_ug: 'BrighterMonday Uganda',
  reliefweb_ug: 'ReliefWeb',
  newvision_ug: 'New Vision Uganda',
};

function timeAgo(dateStr: string | null) {
  if (!dateStr) return '';
  const diff = Date.now() - new Date(dateStr).getTime();
  const days = Math.floor(diff / 86400000);
  if (days === 0) return 'Today';
  if (days === 1) return 'Yesterday';
  if (days < 7) return `${days} days ago`;
  if (days < 30) return `${Math.floor(days / 7)} weeks ago`;
  return `${Math.floor(days / 30)} months ago`;
}

export default function JobDetailPage() {
  const { id } = useParams();
  const router = useRouter();
  const { isAuthenticated } = useAuth();

  const [job, setJob] = useState<Job | null>(null);
  const [loading, setLoading] = useState(true);
  const [isSaved, setIsSaved] = useState(false);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!id) return;
    api.get(`/jobs/${id}`).then(r => {
      setJob(r.data);
      setLoading(false);
    }).catch(() => {
      setLoading(false);
    });
  }, [id]);

  useEffect(() => {
    if (!isAuthenticated || !id) return;
    api.get('/jobs/saved').then(r => {
      const ids = (r.data.saved_jobs || []).map((s: { job_id: number }) => s.job_id);
      setIsSaved(ids.includes(Number(id)));
    }).catch(() => {});
  }, [isAuthenticated, id]);

  const handleSave = async () => {
    if (!isAuthenticated) { router.push('/login'); return; }
    setSaving(true);
    try {
      if (isSaved) {
        await api.delete(`/jobs/${id}/unsave`);
        setIsSaved(false);
      } else {
        await api.post(`/jobs/${id}/save`);
        setIsSaved(true);
      }
    } finally {
      setSaving(false);
    }
  };

  if (loading) return (
    <div className="flex justify-center items-center min-h-[50vh]">
      <Loader2 className="w-7 h-7 text-green-600 animate-spin" />
    </div>
  );

  if (!job) return (
    <div className="max-w-3xl mx-auto px-4 py-16 text-center">
      <p className="text-slate-500 mb-4">Job not found or has been removed.</p>
      <Link href="/jobs" className="text-green-600 hover:underline text-sm">← Back to jobs</Link>
    </div>
  );

  return (
    <div className="max-w-3xl mx-auto px-4 py-8">
      <Link href="/jobs" className="inline-flex items-center gap-1 text-sm text-slate-500 hover:text-slate-800 mb-6">
        <ArrowLeft className="w-4 h-4" /> Back to jobs
      </Link>

      <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm">
        {/* Header */}
        <div className="flex items-start justify-between gap-4 mb-4">
          <div>
            <h1 className="text-2xl font-bold text-slate-900 leading-snug mb-1">{job.title}</h1>
            <div className="flex items-center gap-2 text-slate-600 text-sm">
              <Building2 className="w-4 h-4" />
              <span className="font-medium">{job.company || 'Unknown Company'}</span>
            </div>
          </div>
          <button
            onClick={handleSave}
            disabled={saving}
            className={`flex items-center gap-1.5 px-3 py-2 rounded-xl border text-sm font-medium transition-colors ${
              isSaved
                ? 'bg-green-50 border-green-300 text-green-700'
                : 'bg-white border-slate-200 text-slate-600 hover:border-green-400 hover:text-green-700'
            }`}
          >
            {isSaved ? <BookmarkCheck className="w-4 h-4" /> : <Bookmark className="w-4 h-4" />}
            {isSaved ? 'Saved' : 'Save'}
          </button>
        </div>

        {/* Meta chips */}
        <div className="flex flex-wrap gap-2 mb-6">
          {job.location && (
            <span className="flex items-center gap-1 text-sm text-slate-600 bg-slate-100 px-3 py-1 rounded-full">
              <MapPin className="w-3.5 h-3.5" /> {job.location}
            </span>
          )}
          {job.job_type && (
            <span className="text-sm text-green-700 bg-green-100 px-3 py-1 rounded-full">{job.job_type}</span>
          )}
          <span className="text-sm text-slate-600 bg-slate-100 px-3 py-1 rounded-full">
            {SOURCE_LABELS[job.source] || job.source}
          </span>
          {job.pub_date && (
            <span className="flex items-center gap-1 text-sm text-slate-500 bg-slate-100 px-3 py-1 rounded-full">
              <Clock className="w-3.5 h-3.5" /> Posted {timeAgo(job.pub_date)}
            </span>
          )}
        </div>

        {/* Description */}
        {job.description ? (
          <div className="prose prose-sm max-w-none text-slate-700 leading-relaxed whitespace-pre-wrap border-t border-slate-100 pt-5">
            {job.description}
          </div>
        ) : (
          <p className="text-slate-400 text-sm italic border-t border-slate-100 pt-5">No description available.</p>
        )}

        {/* CTA */}
        <div className="border-t border-slate-100 mt-6 pt-5 flex gap-3">
          <a
            href={job.link}
            target="_blank"
            rel="noopener noreferrer"
            className="flex items-center gap-2 bg-green-600 hover:bg-green-500 text-white px-5 py-2.5 rounded-xl font-medium text-sm transition-colors"
          >
            Apply Now <ExternalLink className="w-4 h-4" />
          </a>
          <button
            onClick={handleSave}
            disabled={saving}
            className="flex items-center gap-2 border border-slate-200 hover:border-green-400 text-slate-700 px-5 py-2.5 rounded-xl font-medium text-sm transition-colors"
          >
            {isSaved ? <BookmarkCheck className="w-4 h-4 text-green-600" /> : <Bookmark className="w-4 h-4" />}
            {isSaved ? 'Saved' : 'Save Job'}
          </button>
        </div>
      </div>
    </div>
  );
}
