'use client';
import { useEffect, useState } from 'react';
import { useParams, useRouter } from 'next/navigation';
import Link from 'next/link';
import {
  ArrowLeft, Bookmark, BookmarkCheck, Building2, CalendarClock, CheckCircle2, Clock, ExternalLink,
  MapPin, Share2, Wifi,
} from 'lucide-react';
import api, { errorMessage } from '@/lib/api';
import { ApplicationStatus, Job } from '@/types';
import { useAuth } from '@/lib/auth';
import Spinner from '@/components/Spinner';
import { APPLICATION_STATUSES, capitalize, COUNTRY_NAMES, daysUntil, formatDate, JOB_TYPE_COLORS, STATUS_STYLES, timeAgo } from '@/lib/format';

export default function JobDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { isAuthenticated, loading: authLoading } = useAuth();

  const [job, setJob] = useState<Job | null>(null);
  const [similar, setSimilar] = useState<Job[]>([]);
  const [loading, setLoading] = useState(true);
  const [notFound, setNotFound] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    if (!id || authLoading) return;
    let cancelled = false;
    api.get(`/jobs/${id}`)
      .then((r) => { if (!cancelled) setJob(r.data); })
      .catch(() => { if (!cancelled) setNotFound(true); })
      .finally(() => { if (!cancelled) setLoading(false); });
    api.get(`/jobs/${id}/similar`).then((r) => { if (!cancelled) setSimilar(r.data.jobs || []); }).catch(() => {});
    return () => { cancelled = true; };
  }, [id, authLoading]);

  useEffect(() => {
    if (job) document.title = `${job.title}${job.company ? ` at ${job.company}` : ''} | JobScout`;
  }, [job]);

  const requireLogin = () => router.push(`/login?next=${encodeURIComponent(`/jobs/${id}`)}`);

  const toggleSave = async () => {
    if (!isAuthenticated) return requireLogin();
    if (!job) return;
    setBusy(true);
    try {
      if (job.is_saved) await api.delete(`/jobs/${id}/unsave`);
      else await api.post(`/jobs/${id}/save`);
      setJob({ ...job, is_saved: !job.is_saved });
    } catch (err) {
      setMessage(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const markApplied = async () => {
    if (!isAuthenticated) return requireLogin();
    if (!job) return;
    setBusy(true);
    try {
      const { data } = await api.post(`/jobs/${id}/apply`, {});
      setJob({ ...job, is_applied: true, application_status: 'applied', application_id: data.application.id });
      setMessage('Added to your applications. Good luck!');
    } catch (err) {
      setMessage(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const changeStatus = async (status: ApplicationStatus) => {
    if (!job?.application_id) return;
    setBusy(true);
    try {
      await api.put(`/jobs/applications/${job.application_id}`, { status });
      setJob({ ...job, application_status: status });
    } catch (err) {
      setMessage(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const share = async () => {
    const url = window.location.href;
    if (navigator.share) {
      try { await navigator.share({ title: job?.title, url }); } catch { /* cancelled */ }
      return;
    }
    await navigator.clipboard.writeText(url);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  if (loading) return <Spinner className="min-h-[50vh] items-center" />;

  if (notFound || !job) return (
    <div className="max-w-3xl mx-auto px-4 py-16 text-center">
      <p className="text-slate-500 mb-4">This job is no longer listed. It may have closed.</p>
      <Link href="/jobs" className="text-green-600 hover:underline text-sm">← Back to jobs</Link>
    </div>
  );

  const closesIn = daysUntil(job.expiry_date);
  const typeColor = JOB_TYPE_COLORS[job.job_type ?? ''] ?? 'bg-slate-100 text-slate-600';

  return (
    <div className="max-w-3xl mx-auto px-4 py-8">
      <button onClick={() => (window.history.length > 1 ? router.back() : router.push('/jobs'))}
        className="inline-flex items-center gap-1 text-sm text-slate-500 hover:text-slate-800 mb-6">
        <ArrowLeft className="w-4 h-4" /> Back to jobs
      </button>

      <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm">
        <div className="flex items-start justify-between gap-4 mb-4">
          <div className="min-w-0">
            <h1 className="text-2xl font-bold text-slate-900 leading-snug mb-1">{job.title}</h1>
            <div className="flex items-center gap-2 text-slate-600 text-sm">
              <Building2 className="w-4 h-4 shrink-0" />
              <span className="font-medium">{job.company || 'Company not listed'}</span>
            </div>
          </div>
          <div className="flex gap-2 shrink-0">
            <button onClick={share} className="p-2 rounded-xl border border-slate-200 text-slate-600 hover:border-green-400" aria-label="Share this job">
              <Share2 className="w-4 h-4" />
            </button>
            <button
              onClick={toggleSave}
              disabled={busy}
              aria-pressed={!!job.is_saved}
              className={`flex items-center gap-1.5 px-3 py-2 rounded-xl border text-sm font-medium transition-colors ${job.is_saved ? 'bg-green-50 border-green-300 text-green-700' : 'bg-white border-slate-200 text-slate-600 hover:border-green-400 hover:text-green-700'}`}
            >
              {job.is_saved ? <BookmarkCheck className="w-4 h-4" /> : <Bookmark className="w-4 h-4" />}
              {job.is_saved ? 'Saved' : 'Save'}
            </button>
          </div>
        </div>
        {copied && <p className="text-xs text-green-700 mb-2">Link copied</p>}

        <div className="flex flex-wrap gap-2 mb-6">
          {job.location && (
            <span className="flex items-center gap-1 text-sm text-slate-600 bg-slate-100 px-3 py-1 rounded-full">
              <MapPin className="w-3.5 h-3.5" /> {job.location}
              {job.country && !job.location.toLowerCase().includes((COUNTRY_NAMES[job.country] ?? '').toLowerCase())
                ? `, ${COUNTRY_NAMES[job.country] ?? job.country}` : ''}
            </span>
          )}
          {job.is_remote && (
            <span className="flex items-center gap-1 text-sm text-sky-700 bg-sky-100 px-3 py-1 rounded-full"><Wifi className="w-3.5 h-3.5" /> Remote</span>
          )}
          {job.job_type && <span className={`text-sm px-3 py-1 rounded-full ${typeColor}`}>{job.job_type}</span>}
          {job.category && <span className="text-sm text-slate-600 bg-slate-100 px-3 py-1 rounded-full">{job.category}</span>}
          {job.salary && <span className="text-sm text-emerald-700 bg-emerald-50 px-3 py-1 rounded-full">{job.salary}</span>}
          {job.pub_date && (
            <span className="flex items-center gap-1 text-sm text-slate-500 bg-slate-100 px-3 py-1 rounded-full">
              <Clock className="w-3.5 h-3.5" /> Posted {timeAgo(job.pub_date).toLowerCase()}
            </span>
          )}
          {closesIn !== null && closesIn >= 0 && (
            <span className={`flex items-center gap-1 text-sm px-3 py-1 rounded-full ${closesIn <= 3 ? 'bg-red-50 text-red-700' : 'bg-slate-100 text-slate-500'}`}>
              <CalendarClock className="w-3.5 h-3.5" /> Closes {formatDate(job.expiry_date)}
            </span>
          )}
        </div>

        {job.description ? (
          <div className="text-[15px] max-w-none text-slate-700 leading-relaxed whitespace-pre-wrap break-words border-t border-slate-100 pt-5">
            {job.description}
          </div>
        ) : (
          <p className="text-slate-400 text-sm italic border-t border-slate-100 pt-5">
            The source didn&apos;t include a description. Open the original listing for the full details.
          </p>
        )}

        <p className="text-xs text-slate-400 mt-6">
          Listed via {job.source_label || job.source}. Always apply on the employer&apos;s or job board&apos;s own page,
          and never pay to apply for a job.
        </p>

        <div className="border-t border-slate-100 mt-4 pt-5 flex flex-wrap items-center gap-3">
          <a
            href={job.link}
            target="_blank"
            rel="noopener noreferrer nofollow"
            className="flex items-center gap-2 bg-green-600 hover:bg-green-500 text-white px-5 py-2.5 rounded-xl font-medium text-sm transition-colors"
          >
            Apply on {job.source_label || 'the original site'} <ExternalLink className="w-4 h-4" />
          </a>
          {job.is_applied ? (
            <label className="flex items-center gap-2 text-sm text-slate-600">
              <CheckCircle2 className="w-4 h-4 text-blue-600" /> Tracking:
              <select
                value={job.application_status ?? 'applied'}
                onChange={(e) => changeStatus(e.target.value as ApplicationStatus)}
                disabled={busy}
                className={`text-xs font-medium px-2.5 py-1.5 rounded-lg border-0 outline-none ${STATUS_STYLES[job.application_status ?? 'applied']}`}
              >
                {APPLICATION_STATUSES.map((s) => <option key={s} value={s} className="bg-white text-slate-900">{capitalize(s)}</option>)}
              </select>
            </label>
          ) : (
            <button
              onClick={markApplied}
              disabled={busy}
              className="flex items-center gap-2 border border-slate-200 hover:border-blue-400 text-slate-700 px-5 py-2.5 rounded-xl font-medium text-sm transition-colors"
            >
              <CheckCircle2 className="w-4 h-4" /> I applied
            </button>
          )}
        </div>
        {message && <p className="text-sm text-slate-600 mt-3" role="status">{message}</p>}
      </div>

      {similar.length > 0 && (
        <section className="mt-8">
          <h2 className="text-lg font-semibold text-slate-900 mb-3">Similar jobs</h2>
          <ul className="grid gap-2">
            {similar.map((s) => (
              <li key={s.id}>
                <Link href={`/jobs/${s.id}`} className="block bg-white border border-slate-200 rounded-xl px-4 py-3 hover:border-green-300">
                  <span className="font-medium text-slate-900">{s.title}</span>
                  <span className="block text-xs text-slate-500 mt-0.5">
                    {[s.company, s.location].filter(Boolean).join(' · ')} · {timeAgo(s.pub_date, true)}
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
