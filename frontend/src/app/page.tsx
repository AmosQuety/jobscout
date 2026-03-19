'use client';
import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { Search, Briefcase, Globe, TrendingUp, ArrowRight } from 'lucide-react';
import api from '@/lib/api';
import JobCard from '@/components/JobCard';
import JobCardSkeleton from '@/components/JobCardSkeleton';
import { Job } from '@/types';

const SECTOR_COUNT = 8; // Approximate — updated manually each quarter

export default function HomePage() {
  const [recentJobs, setRecentJobs] = useState<Job[]>([]);
  const [stats, setStats] = useState({ total: 0, sources: 0 });
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const router = useRouter();

  useEffect(() => {
    setLoading(true);
    
    // Fetch jobs
    const jobsPromise = api.get('/jobs', { params: { per_page: 6, sort_by: 'pub_date', order: 'desc' } });
    
    // Fetch sources count
    const sourcesPromise = api.get('/jobs/sources');

    Promise.all([jobsPromise, sourcesPromise])
      .then(([jobsRes, sourcesRes]) => {
        setRecentJobs(jobsRes.data.jobs || []);
        setStats({ 
          total: jobsRes.data.pagination?.total || 0, 
          sources: (sourcesRes.data.sources || []).length 
        });
      })
      .catch(e => {
        console.error("Home fetch error:", e);
      })
      .finally(() => setLoading(false));
  }, []);

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    if (search.trim()) router.push(`/jobs?search=${encodeURIComponent(search)}`);
    else router.push('/jobs');
  };

  return (
    <div>
      {/* Hero */}
      <section className="bg-gradient-to-br from-slate-900 via-slate-800 to-green-900 text-white py-20 px-4">
        <div className="max-w-3xl mx-auto text-center">
          <div className="inline-flex items-center gap-2 bg-green-900/60 text-green-300 text-xs font-medium px-3 py-1 rounded-full mb-6 border border-green-700/50">
            <span className="w-1.5 h-1.5 bg-green-400 rounded-full animate-pulse" />
            Jobs aggregated from top Uganda boards
          </div>
          <h1 className="text-4xl sm:text-5xl font-bold leading-tight mb-4">
            Find Your Next Job<br />
            <span className="text-green-400">in Uganda</span>
          </h1>
          <p className="text-slate-400 text-lg mb-10">
            One place for jobs from BrighterMonday, ReliefWeb, New Vision and more.
          </p>

          {/* Search bar */}
          <form onSubmit={handleSearch} className="flex gap-2 max-w-xl mx-auto">
            <div className="flex-1 flex items-center gap-2 bg-white rounded-xl px-4 py-3 shadow-lg">
              <Search className="w-4 h-4 text-slate-400 shrink-0" />
              <input
                type="text"
                placeholder="Job title, company, or keyword..."
                value={search}
                onChange={e => setSearch(e.target.value)}
                className="flex-1 text-slate-900 placeholder-slate-400 outline-none text-sm bg-transparent"
              />
            </div>
            <button
              type="submit"
              className="bg-green-600 hover:bg-green-500 text-white px-6 py-3 rounded-xl font-medium text-sm transition-colors"
            >
              Search
            </button>
          </form>
        </div>
      </section>

      {/* Stats bar */}
      <section className="bg-white border-b border-slate-200">
        <div className="max-w-6xl mx-auto px-4 py-5 flex flex-wrap justify-center gap-10">
          {[
            { icon: <Briefcase className="w-5 h-5 text-green-600" />, label: 'Active Jobs', value: stats.total },
            { icon: <Globe className="w-5 h-5 text-blue-600" />, label: 'Job Sources', value: stats.sources },
            { icon: <TrendingUp className="w-5 h-5 text-purple-600" />, label: 'Sectors', value: SECTOR_COUNT },
          ].map(s => (
            <div key={s.label} className="flex items-center gap-3">
              <div className="p-2 bg-slate-100 rounded-lg">{s.icon}</div>
              <div>
                <div className="text-xl font-bold text-slate-900">{s.value}+</div>
                <div className="text-xs text-slate-500">{s.label}</div>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Recent jobs */}
      <section className="max-w-6xl mx-auto px-4 py-12">
        <div className="flex items-center justify-between mb-6">
          <h2 className="text-xl font-bold text-slate-900">Latest Opportunities</h2>
          <Link href="/jobs" className="flex items-center gap-1 text-sm text-green-700 hover:text-green-600 font-medium">
            View all <ArrowRight className="w-4 h-4" />
          </Link>
        </div>

        {loading ? (
          <div className="grid gap-3">
            {[...Array(6)].map((_, i) => <JobCardSkeleton key={i} />)}
          </div>
        ) : recentJobs.length === 0 ? (
          <div className="text-center py-12 text-slate-400">
            <Briefcase className="w-10 h-10 mx-auto mb-3 opacity-30" />
            <p>No jobs yet. Run <code className="bg-slate-100 text-slate-600 px-1.5 py-0.5 rounded text-xs">flask seed-jobs</code> in the backend.</p>
          </div>
        ) : (
          <div className="grid gap-3">
            {recentJobs.map(job => <JobCard key={job.id} job={job} />)}
          </div>
        )}

        {recentJobs.length > 0 && (
          <div className="text-center mt-8">
            <Link href="/jobs" className="inline-flex items-center gap-2 bg-green-600 hover:bg-green-500 text-white px-6 py-3 rounded-xl font-medium transition-colors">
              Browse All Jobs <ArrowRight className="w-4 h-4" />
            </Link>
          </div>
        )}
      </section>
    </div>
  );
}
