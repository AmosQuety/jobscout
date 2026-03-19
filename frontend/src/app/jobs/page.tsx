'use client';
import { useEffect, useState, useCallback, Suspense } from 'react';
import { useSearchParams, useRouter } from 'next/navigation';
import { Search, SlidersHorizontal, X, ChevronLeft, ChevronRight, Loader2 } from 'lucide-react';
import api from '@/lib/api';
import JobCard from '@/components/JobCard';
import JobCardSkeleton from '@/components/JobCardSkeleton';
import { JobsResponse, JobFilters } from '@/types';
import { useAuth } from '@/lib/auth';

const LOCATIONS = ['Kampala', 'Entebbe', 'Jinja', 'Mbarara', 'Gulu', 'Arua', 'Remote'];
const JOB_TYPES = ['Full-time', 'Part-time', 'Contract', 'Internship'];
const COUNTRIES = [
  { value: 'UG', label: 'Uganda' },
  { value: 'KE', label: 'Kenya' },
  { value: 'TZ', label: 'Tanzania' },
];
const SOURCES = [
  { value: 'brightermonday_ug', label: 'BrighterMonday' },
  { value: 'reliefweb_ug',      label: 'ReliefWeb' },
  { value: 'newvision_ug',      label: 'New Vision' },
  { value: 'jobweb_ug',         label: 'Jobweb Uganda' },
  { value: 'ngorecruitment',    label: 'NGO Recruitment' },
  { value: 'unjobs_ug',         label: 'UN Jobs' },
  { value: 'csc_ug',            label: 'CSC Uganda' },
  { value: 'dailymonitor_ug',   label: 'Daily Monitor' },
  { value: 'myjobs_ug',         label: 'MyJobs Uganda' },
  { value: 'brightermonday_ke', label: 'BrighterMonday Kenya' },
  { value: 'fuzu_ke',           label: 'Fuzu Kenya' },
  { value: 'reliefweb_ke',      label: 'ReliefWeb Kenya' },
  { value: 'reliefweb_tz',      label: 'ReliefWeb Tanzania' },
];

function JobsContent() {
  const searchParams = useSearchParams();
  const router = useRouter();
  const { isAuthenticated } = useAuth();

  const [data, setData] = useState<JobsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [fetchError, setFetchError] = useState<string | null>(null);
  const [savedIds, setSavedIds] = useState<Set<number>>(new Set());
  const [filters, setFilters] = useState<JobFilters>({
    search: searchParams.get('search') || '',
    country: searchParams.get('country') || '',
    location: searchParams.get('location') || '',
    job_type: searchParams.get('job_type') || '',
    source: searchParams.get('source') || '',
    page: 1,
    per_page: 15,
    sort_by: 'pub_date',
    order: 'desc',
  });
  const [showFilters, setShowFilters] = useState(false);

  const fetchJobs = useCallback(async (f: JobFilters) => {
    setLoading(true);
    setFetchError(null);
    try {
      const params = Object.fromEntries(
        Object.entries(f).filter(([, v]) => v !== '' && v !== undefined)
      );
      const res = await api.get('/jobs', { params });
      setData(res.data);
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { error?: string; message?: string } } })
        ?.response?.data?.error ?? 'Failed to load jobs. Is the backend running?';
      setFetchError(msg);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { fetchJobs(filters); }, [filters, fetchJobs]);

  useEffect(() => {
    if (!isAuthenticated) return;
    api.get('/jobs/saved').then(r => {
      setSavedIds(new Set((r.data.saved_jobs || []).map((s: { job_id: number }) => s.job_id)));
    }).catch(() => {});
  }, [isAuthenticated]);

  const update = (key: keyof JobFilters, value: string | number) => {
    setFilters(f => ({ ...f, [key]: value, page: key !== 'page' ? 1 : (value as number) }));
  };

  const clearFilters = () => setFilters(f => ({
    ...f,
    search: '',
    country: '',
    location: '',
    job_type: '',
    source: '',
    page: 1,
  }));

  const handleSave = async (jobId: number) => {
    if (!isAuthenticated) { router.push('/login'); return; }
    try {
      if (savedIds.has(jobId)) {
        await api.delete(`/jobs/${jobId}/unsave`);
        setSavedIds(s => { const n = new Set(s); n.delete(jobId); return n; });
      } else {
        await api.post(`/jobs/${jobId}/save`);
        setSavedIds(s => new Set(s).add(jobId));
      }
    } catch { /* ignore */ }
  };

  const activeFilterCount = [filters.country, filters.location, filters.job_type, filters.source].filter(Boolean).length;

  return (
    <div className="max-w-6xl mx-auto px-4 py-8">
      {/* Search + filter bar */}
      <div className="flex gap-2 mb-6">
        <div className="flex-1 flex items-center gap-2 bg-white border border-slate-200 rounded-xl px-4 py-2.5 shadow-sm">
          <Search className="w-4 h-4 text-slate-400 shrink-0" />
          <input
            type="text"
            placeholder="Search jobs..."
            value={filters.search}
            onChange={e => update('search', e.target.value)}
            className="flex-1 text-slate-900 placeholder-slate-400 outline-none text-sm"
          />
          {filters.search && (
            <button onClick={() => update('search', '')} className="text-slate-400 hover:text-slate-600">
              <X className="w-3.5 h-3.5" />
            </button>
          )}
        </div>
        <button
          onClick={() => setShowFilters(v => !v)}
          className={`flex items-center gap-2 px-4 py-2.5 rounded-xl border text-sm font-medium transition-colors ${showFilters ? 'bg-green-600 border-green-600 text-white' : 'bg-white border-slate-200 text-slate-700 hover:border-green-400'}`}
        >
          <SlidersHorizontal className="w-4 h-4" />
          Filters {activeFilterCount > 0 && <span className="bg-white/30 rounded-full w-5 h-5 flex items-center justify-center text-xs">{activeFilterCount}</span>}
        </button>
      </div>

      {/* Filters panel */}
      {showFilters && (
        <div className="bg-white border border-slate-200 rounded-xl p-4 mb-6 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <div>
            <label className="text-xs font-semibold text-slate-500 uppercase tracking-wide mb-1.5 block">Country</label>
            <select
              value={filters.country}
              onChange={e => update('country', e.target.value)}
              className="w-full text-sm border border-slate-200 rounded-lg px-3 py-2 text-slate-700 outline-none focus:border-green-400"
            >
              <option value="">All countries</option>
              {COUNTRIES.map(c => <option key={c.value} value={c.value}>{c.label}</option>)}
            </select>
          </div>
          <div>
            <label className="text-xs font-semibold text-slate-500 uppercase tracking-wide mb-1.5 block">Location</label>
            <select
              value={filters.location}
              onChange={e => update('location', e.target.value)}
              className="w-full text-sm border border-slate-200 rounded-lg px-3 py-2 text-slate-700 outline-none focus:border-green-400"
            >
              <option value="">All locations</option>
              {LOCATIONS.map(l => <option key={l} value={l}>{l}</option>)}
            </select>
          </div>
          <div>
            <label className="text-xs font-semibold text-slate-500 uppercase tracking-wide mb-1.5 block">Job Type</label>
            <select
              value={filters.job_type}
              onChange={e => update('job_type', e.target.value)}
              className="w-full text-sm border border-slate-200 rounded-lg px-3 py-2 text-slate-700 outline-none focus:border-green-400"
            >
              <option value="">All types</option>
              {JOB_TYPES.map(t => <option key={t} value={t}>{t}</option>)}
            </select>
          </div>
          <div>
            <label className="text-xs font-semibold text-slate-500 uppercase tracking-wide mb-1.5 block">Source</label>
            <select
              value={filters.source}
              onChange={e => update('source', e.target.value)}
              className="w-full text-sm border border-slate-200 rounded-lg px-3 py-2 text-slate-700 outline-none focus:border-green-400"
            >
              <option value="">All sources</option>
              {SOURCES.map(s => <option key={s.value} value={s.value}>{s.label}</option>)}
            </select>
          </div>
          {activeFilterCount > 0 && (
            <div className="sm:col-span-2 lg:col-span-4 flex justify-end">
              <button onClick={clearFilters} className="text-xs text-red-500 hover:text-red-700 flex items-center gap-1">
                <X className="w-3 h-3" /> Clear filters
              </button>
            </div>
          )}
        </div>
      )}

      {/* Results header */}
      <div className="flex items-center justify-between mb-4">
        <p className="text-sm text-slate-500">
          {loading ? 'Loading...' : `${data?.pagination.total ?? 0} jobs found`}
        </p>
        <select
          value={`${filters.sort_by}|${filters.order}`}
          onChange={e => {
            const [field, ord] = e.target.value.split('|');
            setFilters(f => ({ ...f, sort_by: field, order: ord, page: 1 }));
          }}
          className="text-sm border border-slate-200 rounded-lg px-3 py-1.5 text-slate-700 outline-none focus:border-green-400 bg-white"
        >
          <option value="pub_date|desc">Newest first</option>
          <option value="pub_date|asc">Oldest first</option>
        </select>
      </div>

      {/* Job list */}
      {loading ? (
        <div className="grid gap-3">
          {[...Array(10)].map((_, i) => <JobCardSkeleton key={i} />)}
        </div>
      ) : fetchError ? (
        <div className="text-center py-16">
          <div className="bg-red-50 border border-red-200 rounded-xl p-6 max-w-md mx-auto">
            <p className="text-red-700 font-medium">Error loading jobs</p>
            <p className="text-red-500 text-sm mt-1">{fetchError}</p>
            <button onClick={() => fetchJobs(filters)} className="mt-4 text-sm bg-red-600 text-white px-4 py-2 rounded-lg hover:bg-red-500">
              Retry
            </button>
          </div>
        </div>
      ) : data?.jobs.length === 0 ? (
        <div className="text-center py-16 text-slate-400">
          <Search className="w-10 h-10 mx-auto mb-3 opacity-30" />
          <p className="font-medium">No jobs match your search</p>
          <button onClick={clearFilters} className="mt-2 text-sm text-green-600 hover:underline">Clear filters</button>
        </div>
      ) : (
        <div className="grid gap-3">
          {data?.jobs.map(job => (
            <JobCard
              key={job.id}
              job={job}
              isSaved={savedIds.has(job.id)}
              onSave={handleSave}
            />
          ))}
        </div>
      )}

      {/* Pagination */}
      {data && data.pagination.pages > 1 && (
        <div className="flex items-center justify-center gap-2 mt-8">
          <button
            onClick={() => update('page', filters.page! - 1)}
            disabled={filters.page === 1}
            className="p-2 rounded-lg border border-slate-200 text-slate-600 hover:border-green-400 disabled:opacity-40 disabled:cursor-not-allowed"
          >
            <ChevronLeft className="w-4 h-4" />
          </button>
          <span className="text-sm text-slate-600">
            Page {filters.page} of {data.pagination.pages}
          </span>
          <button
            onClick={() => update('page', filters.page! + 1)}
            disabled={filters.page === data.pagination.pages}
            className="p-2 rounded-lg border border-slate-200 text-slate-600 hover:border-green-400 disabled:opacity-40 disabled:cursor-not-allowed"
          >
            <ChevronRight className="w-4 h-4" />
          </button>
        </div>
      )}
    </div>
  );
}

export default function JobsPage() {
  return (
    <Suspense fallback={<div className="flex justify-center py-20"><Loader2 className="w-7 h-7 text-green-600 animate-spin" /></div>}>
      <JobsContent />
    </Suspense>
  );
}
