'use client';
import { Suspense, useCallback, useEffect, useMemo, useState } from 'react';
import { usePathname, useRouter, useSearchParams } from 'next/navigation';
import Link from 'next/link';
import { Bell, ChevronLeft, ChevronRight, Search, SlidersHorizontal, X } from 'lucide-react';
import api, { errorMessage } from '@/lib/api';
import JobCard from '@/components/JobCard';
import JobCardSkeleton from '@/components/JobCardSkeleton';
import Spinner from '@/components/Spinner';
import { Facets, JobsResponse } from '@/types';
import { useAuth } from '@/lib/auth';
import { useDebounce } from '@/lib/useDebounce';
import { COUNTRY_NAMES } from '@/lib/format';

const FILTER_KEYS = ['search', 'country', 'location', 'job_type', 'source', 'remote', 'days'] as const;
type FilterKey = (typeof FILTER_KEYS)[number];
const PER_PAGE = 15;
const DAY_OPTIONS = [
  { value: '1', label: 'Last 24 hours' },
  { value: '3', label: 'Last 3 days' },
  { value: '7', label: 'Last week' },
  { value: '30', label: 'Last month' },
];

const selectClass =
  'w-full text-sm border border-slate-200 rounded-lg px-3 py-2 text-slate-700 bg-white outline-none focus:border-green-400';

function JobsContent() {
  const params = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const { isAuthenticated } = useAuth();

  // The URL is the source of truth, so searches can be shared and bookmarked.
  const filters = useMemo(() => {
    const f: Partial<Record<FilterKey, string>> = {};
    FILTER_KEYS.forEach((k) => {
      const v = params.get(k);
      if (v) f[k] = v;
    });
    return f;
  }, [params]);
  const page = Math.max(Number(params.get('page')) || 1, 1);
  const sort = params.get('sort') || 'newest';

  const [searchInput, setSearchInput] = useState(filters.search ?? '');
  const debouncedSearch = useDebounce(searchInput, 400);
  const [data, setData] = useState<JobsResponse | null>(null);
  const [facets, setFacets] = useState<Facets | null>(null);
  const [loading, setLoading] = useState(true);
  const [fetchError, setFetchError] = useState<string | null>(null);
  const [savedIds, setSavedIds] = useState<Set<number>>(new Set());
  const [showFilters, setShowFilters] = useState(false);
  const [alertState, setAlertState] = useState<'idle' | 'saving' | 'saved' | string>('idle');

  const setParams = useCallback(
    (changes: Record<string, string | null>, resetPage = true) => {
      const next = new URLSearchParams(params.toString());
      Object.entries(changes).forEach(([k, v]) => (v ? next.set(k, v) : next.delete(k)));
      if (resetPage) next.delete('page');
      const qs = next.toString();
      router.replace(qs ? `${pathname}?${qs}` : pathname, { scroll: false });
    },
    [params, pathname, router]
  );

  // Push the debounced search box into the URL.
  useEffect(() => {
    if ((debouncedSearch || '') !== (filters.search || '')) {
      setParams({ search: debouncedSearch.trim() || null });
    }
  }, [debouncedSearch]); // eslint-disable-line react-hooks/exhaustive-deps

  const load = useCallback(async () => {
    setLoading(true);
    setFetchError(null);
    try {
      const [sort_by, order] = sort === 'oldest' ? ['pub_date', 'asc'] : sort === 'popular' ? ['view_count', 'desc'] : ['pub_date', 'desc'];
      const res = await api.get('/jobs', { params: { ...filters, page, per_page: PER_PAGE, sort_by, order } });
      setData(res.data);
    } catch (err) {
      setFetchError(errorMessage(err, 'Failed to load jobs.'));
    } finally {
      setLoading(false);
    }
  }, [filters, page, sort]);

  useEffect(() => {
    load();
    setAlertState('idle');
  }, [load]);

  useEffect(() => {
    api.get('/jobs/facets').then((r) => setFacets(r.data)).catch(() => {});
  }, []);

  useEffect(() => {
    if (!isAuthenticated) return;
    api.get('/jobs/saved/ids').then((r) => setSavedIds(new Set(r.data.job_ids || []))).catch(() => {});
  }, [isAuthenticated]);

  const clearFilters = () => {
    setSearchInput('');
    router.replace(pathname, { scroll: false });
  };

  const handleSave = async (jobId: number) => {
    if (!isAuthenticated) {
      router.push(`/login?next=${encodeURIComponent(pathname + '?' + params.toString())}`);
      return;
    }
    const wasSaved = savedIds.has(jobId);
    setSavedIds((s) => {
      const n = new Set(s);
      if (wasSaved) n.delete(jobId);
      else n.add(jobId);
      return n;
    });
    try {
      if (wasSaved) await api.delete(`/jobs/${jobId}/unsave`);
      else await api.post(`/jobs/${jobId}/save`);
    } catch {
      setSavedIds((s) => {
        const n = new Set(s);
        if (wasSaved) n.add(jobId);
        else n.delete(jobId);
        return n;
      });
    }
  };

  const createAlert = async () => {
    if (!isAuthenticated) {
      router.push(`/login?next=${encodeURIComponent(pathname + '?' + params.toString())}`);
      return;
    }
    setAlertState('saving');
    try {
      const { days: _days, ...alertFilters } = filters; // eslint-disable-line @typescript-eslint/no-unused-vars
      await api.post('/alerts', { filters: { ...alertFilters, remote: filters.remote === 'true' } });
      setAlertState('saved');
    } catch (err) {
      setAlertState(errorMessage(err, 'Could not create the alert.'));
    }
  };

  const activeFilterCount = ['country', 'location', 'job_type', 'source', 'remote', 'days'].filter(
    (k) => filters[k as FilterKey]
  ).length;
  const countries = facets?.countries?.length
    ? facets.countries
    : Object.entries(COUNTRY_NAMES).map(([value, label]) => ({ value, label, count: 0 }));
  const jobTypes = facets?.known_job_types ?? ['Full-time', 'Part-time', 'Contract', 'Internship', 'Consultancy', 'Volunteer'];
  const totalPages = data?.pagination.pages ?? 0;

  return (
    <div className="max-w-6xl mx-auto px-4 py-8">
      <h1 className="sr-only">Browse jobs</h1>
      <div className="flex gap-2 mb-4">
        <div className="flex-1 flex items-center gap-2 bg-white border border-slate-200 rounded-xl px-4 py-2.5 shadow-sm focus-within:border-green-400">
          <Search className="w-4 h-4 text-slate-400 shrink-0" />
          <input
            type="search"
            aria-label="Search jobs"
            placeholder="Job title, company or keyword…"
            value={searchInput}
            onChange={(e) => setSearchInput(e.target.value)}
            className="flex-1 text-slate-900 placeholder-slate-400 outline-none text-sm bg-transparent"
          />
          {searchInput && (
            <button onClick={() => setSearchInput('')} className="text-slate-400 hover:text-slate-600" aria-label="Clear search">
              <X className="w-3.5 h-3.5" />
            </button>
          )}
        </div>
        <button
          onClick={() => setShowFilters((v) => !v)}
          aria-expanded={showFilters}
          className={`flex items-center gap-2 px-4 py-2.5 rounded-xl border text-sm font-medium transition-colors ${showFilters ? 'bg-green-600 border-green-600 text-white' : 'bg-white border-slate-200 text-slate-700 hover:border-green-400'}`}
        >
          <SlidersHorizontal className="w-4 h-4" />
          <span className="hidden sm:inline">Filters</span>
          {activeFilterCount > 0 && (
            <span className="bg-white/30 rounded-full w-5 h-5 flex items-center justify-center text-xs">{activeFilterCount}</span>
          )}
        </button>
      </div>

      {/* Quick toggles */}
      <div className="flex flex-wrap gap-2 mb-4">
        <button
          onClick={() => setParams({ remote: filters.remote ? null : 'true' })}
          className={`text-xs px-3 py-1.5 rounded-full border transition-colors ${filters.remote ? 'bg-sky-600 border-sky-600 text-white' : 'bg-white border-slate-200 text-slate-600 hover:border-sky-400'}`}
        >
          Remote only{facets ? ` (${facets.remote})` : ''}
        </button>
        {countries.slice(0, 4).map((c) => (
          <button
            key={c.value}
            onClick={() => setParams({ country: filters.country === c.value ? null : c.value })}
            className={`text-xs px-3 py-1.5 rounded-full border transition-colors ${filters.country === c.value ? 'bg-green-600 border-green-600 text-white' : 'bg-white border-slate-200 text-slate-600 hover:border-green-400'}`}
          >
            {c.label || c.value}{c.count ? ` (${c.count})` : ''}
          </button>
        ))}
      </div>

      {showFilters && (
        <div className="bg-white border border-slate-200 rounded-xl p-4 mb-6 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
          <label className="block">
            <span className="text-xs font-semibold text-slate-500 uppercase tracking-wide mb-1.5 block">Country</span>
            <select value={filters.country ?? ''} onChange={(e) => setParams({ country: e.target.value || null })} className={selectClass}>
              <option value="">All countries</option>
              {countries.map((c) => <option key={c.value} value={c.value}>{c.label || c.value}</option>)}
            </select>
          </label>
          <label className="block">
            <span className="text-xs font-semibold text-slate-500 uppercase tracking-wide mb-1.5 block">Town or city</span>
            <input
              defaultValue={filters.location ?? ''}
              onBlur={(e) => setParams({ location: e.target.value.trim() || null })}
              onKeyDown={(e) => { if (e.key === 'Enter') setParams({ location: (e.target as HTMLInputElement).value.trim() || null }); }}
              placeholder="e.g. Gulu"
              className={selectClass}
            />
          </label>
          <label className="block">
            <span className="text-xs font-semibold text-slate-500 uppercase tracking-wide mb-1.5 block">Job type</span>
            <select value={filters.job_type ?? ''} onChange={(e) => setParams({ job_type: e.target.value || null })} className={selectClass}>
              <option value="">All types</option>
              {jobTypes.map((t) => <option key={t} value={t}>{t}</option>)}
            </select>
          </label>
          <label className="block">
            <span className="text-xs font-semibold text-slate-500 uppercase tracking-wide mb-1.5 block">Source</span>
            <select value={filters.source ?? ''} onChange={(e) => setParams({ source: e.target.value || null })} className={selectClass}>
              <option value="">All sources</option>
              {(facets?.sources ?? []).map((s) => <option key={s.value} value={s.value}>{s.label} ({s.count})</option>)}
            </select>
          </label>
          <label className="block">
            <span className="text-xs font-semibold text-slate-500 uppercase tracking-wide mb-1.5 block">Posted</span>
            <select value={filters.days ?? ''} onChange={(e) => setParams({ days: e.target.value || null })} className={selectClass}>
              <option value="">Any time</option>
              {DAY_OPTIONS.map((d) => <option key={d.value} value={d.value}>{d.label}</option>)}
            </select>
          </label>
          {activeFilterCount > 0 && (
            <div className="sm:col-span-2 lg:col-span-5 flex justify-end">
              <button onClick={clearFilters} className="text-xs text-red-500 hover:text-red-700 flex items-center gap-1">
                <X className="w-3 h-3" /> Clear filters
              </button>
            </div>
          )}
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
        <p className="text-sm text-slate-500" aria-live="polite">
          {loading ? 'Loading…' : `${data?.pagination.total ?? 0} jobs found`}
        </p>
        <div className="flex items-center gap-2">
          <button
            onClick={createAlert}
            disabled={alertState === 'saving' || alertState === 'saved'}
            className="flex items-center gap-1.5 text-sm border border-slate-200 bg-white rounded-lg px-3 py-1.5 text-slate-700 hover:border-green-400 disabled:opacity-70"
          >
            <Bell className="w-4 h-4" />
            {alertState === 'saved' ? 'Alert created' : alertState === 'saving' ? 'Saving…' : 'Email me new jobs like these'}
          </button>
          <select
            aria-label="Sort jobs"
            value={sort}
            onChange={(e) => setParams({ sort: e.target.value === 'newest' ? null : e.target.value })}
            className="text-sm border border-slate-200 rounded-lg px-3 py-1.5 text-slate-700 outline-none focus:border-green-400 bg-white"
          >
            <option value="newest">Newest first</option>
            <option value="oldest">Oldest first</option>
            <option value="popular">Most viewed</option>
          </select>
        </div>
      </div>
      {alertState === 'saved' && (
        <p className="text-sm text-green-700 bg-green-50 border border-green-200 rounded-lg px-3 py-2 mb-4">
          You&apos;ll get a daily email when new jobs match this search. <Link href="/alerts" className="underline">Manage alerts</Link>
        </p>
      )}
      {alertState !== 'idle' && alertState !== 'saving' && alertState !== 'saved' && (
        <p className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-lg px-3 py-2 mb-4">{alertState}</p>
      )}

      {loading ? (
        <div className="grid gap-3">{[...Array(8)].map((_, i) => <JobCardSkeleton key={i} />)}</div>
      ) : fetchError ? (
        <div className="text-center py-16">
          <div className="bg-red-50 border border-red-200 rounded-xl p-6 max-w-md mx-auto">
            <p className="text-red-700 font-medium">Error loading jobs</p>
            <p className="text-red-500 text-sm mt-1">{fetchError}</p>
            <button onClick={load} className="mt-4 text-sm bg-red-600 text-white px-4 py-2 rounded-lg hover:bg-red-500">Retry</button>
          </div>
        </div>
      ) : data?.jobs.length === 0 ? (
        <div className="text-center py-16 text-slate-400">
          <Search className="w-10 h-10 mx-auto mb-3 opacity-30" />
          <p className="font-medium">No jobs match your search</p>
          <p className="text-sm mt-1">Try fewer words, or create an alert to hear when one is posted.</p>
          <button onClick={clearFilters} className="mt-3 text-sm text-green-600 hover:underline">Clear search and filters</button>
        </div>
      ) : (
        <div className="grid gap-3">
          {data?.jobs.map((job) => (
            <JobCard key={job.id} job={job} isSaved={savedIds.has(job.id)} onSave={handleSave} />
          ))}
        </div>
      )}

      {totalPages > 1 && (
        <nav className="flex items-center justify-center gap-2 mt-8" aria-label="Pagination">
          <button
            onClick={() => { setParams({ page: String(page - 1) }, false); window.scrollTo({ top: 0, behavior: 'smooth' }); }}
            disabled={page <= 1}
            aria-label="Previous page"
            className="p-2 rounded-lg border border-slate-200 text-slate-600 hover:border-green-400 disabled:opacity-40 disabled:cursor-not-allowed"
          >
            <ChevronLeft className="w-4 h-4" />
          </button>
          <span className="text-sm text-slate-600">Page {page} of {totalPages}</span>
          <button
            onClick={() => { setParams({ page: String(page + 1) }, false); window.scrollTo({ top: 0, behavior: 'smooth' }); }}
            disabled={page >= totalPages}
            aria-label="Next page"
            className="p-2 rounded-lg border border-slate-200 text-slate-600 hover:border-green-400 disabled:opacity-40 disabled:cursor-not-allowed"
          >
            <ChevronRight className="w-4 h-4" />
          </button>
        </nav>
      )}
    </div>
  );
}

export default function JobsPage() {
  return (
    <Suspense fallback={<Spinner />}>
      <JobsContent />
    </Suspense>
  );
}
