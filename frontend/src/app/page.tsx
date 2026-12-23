'use client';
import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { ArrowRight, Bell, Briefcase, Building2, Search, Sparkles, Wifi } from 'lucide-react';
import api from '@/lib/api';
import JobCard from '@/components/JobCard';
import JobCardSkeleton from '@/components/JobCardSkeleton';
import { Job, JobStats } from '@/types';

const POPULAR = ['Software developer', 'Accountant', 'NGO', 'Nurse', 'Internship', 'Data'];

export default function HomePage() {
  const [recentJobs, setRecentJobs] = useState<Job[]>([]);
  const [stats, setStats] = useState<JobStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const router = useRouter();

  useEffect(() => {
    Promise.all([
      api.get('/jobs', { params: { per_page: 6, sort_by: 'pub_date', order: 'desc' } }),
      api.get('/jobs/stats'),
    ])
      .then(([jobsRes, statsRes]) => {
        setRecentJobs(jobsRes.data.jobs || []);
        setStats(statsRes.data);
      })
      .catch(() => { /* the empty state below covers this */ })
      .finally(() => setLoading(false));
  }, []);

  const go = (q: string) => router.push(q.trim() ? `/jobs?search=${encodeURIComponent(q.trim())}` : '/jobs');

  const statItems = [
    { icon: <Briefcase className="w-5 h-5 text-green-600" />, label: 'Open jobs', value: stats?.total_jobs },
    { icon: <Sparkles className="w-5 h-5 text-amber-600" />, label: 'New this week', value: stats?.recent_jobs_7_days },
    { icon: <Building2 className="w-5 h-5 text-blue-600" />, label: 'Employers', value: stats?.companies },
    { icon: <Wifi className="w-5 h-5 text-sky-600" />, label: 'Remote', value: stats?.remote_jobs },
  ];

  return (
    <div>
      <section className="bg-gradient-to-br from-slate-900 via-slate-800 to-green-900 text-white py-16 sm:py-20 px-4">
        <div className="max-w-3xl mx-auto text-center">
          <div className="inline-flex items-center gap-2 bg-green-900/60 text-green-300 text-xs font-medium px-3 py-1 rounded-full mb-6 border border-green-700/50">
            <span className="w-1.5 h-1.5 bg-green-400 rounded-full animate-pulse" />
            Updated every few hours
          </div>
          <h1 className="text-4xl sm:text-5xl font-bold leading-tight mb-4">
            Every job in Uganda<br />
            <span className="text-green-400">and East Africa, in one place</span>
          </h1>
          <p className="text-slate-300 text-lg mb-10">
            We gather openings from UN agencies, NGOs, job boards and company career pages, so you search once.
          </p>

          <form onSubmit={(e) => { e.preventDefault(); go(search); }} className="flex flex-col sm:flex-row gap-2 max-w-xl mx-auto">
            <div className="flex-1 flex items-center gap-2 bg-white rounded-xl px-4 py-3 shadow-lg">
              <Search className="w-4 h-4 text-slate-400 shrink-0" />
              <input
                type="search"
                aria-label="Search jobs"
                placeholder="Job title, company or keyword…"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                className="flex-1 text-slate-900 placeholder-slate-400 outline-none text-sm bg-transparent"
              />
            </div>
            <button type="submit" className="bg-green-600 hover:bg-green-500 text-white px-6 py-3 rounded-xl font-medium text-sm transition-colors">
              Search
            </button>
          </form>
          <div className="flex flex-wrap justify-center gap-2 mt-5">
            {POPULAR.map((p) => (
              <button key={p} onClick={() => go(p)} className="text-xs text-slate-200 bg-white/10 hover:bg-white/20 px-3 py-1 rounded-full">
                {p}
              </button>
            ))}
          </div>
        </div>
      </section>

      <section className="bg-white border-b border-slate-200">
        <div className="max-w-6xl mx-auto px-4 py-5 grid grid-cols-2 sm:grid-cols-4 gap-6">
          {statItems.map((s) => (
            <div key={s.label} className="flex items-center gap-3 justify-center">
              <div className="p-2 bg-slate-100 rounded-lg">{s.icon}</div>
              <div>
                <div className="text-xl font-bold text-slate-900">{s.value ?? '–'}</div>
                <div className="text-xs text-slate-500">{s.label}</div>
              </div>
            </div>
          ))}
        </div>
      </section>

      <section className="max-w-6xl mx-auto px-4 py-12">
        <div className="flex items-center justify-between mb-6">
          <h2 className="text-xl font-bold text-slate-900">Latest opportunities</h2>
          <Link href="/jobs" className="flex items-center gap-1 text-sm text-green-700 hover:text-green-600 font-medium">
            View all <ArrowRight className="w-4 h-4" />
          </Link>
        </div>

        {loading ? (
          <div className="grid gap-3">{[...Array(6)].map((_, i) => <JobCardSkeleton key={i} />)}</div>
        ) : recentJobs.length === 0 ? (
          <div className="text-center py-12 text-slate-400">
            <Briefcase className="w-10 h-10 mx-auto mb-3 opacity-30" />
            <p>No jobs yet. They appear after the first scraper run.</p>
          </div>
        ) : (
          <div className="grid gap-3">
            {recentJobs.map((job) => <JobCard key={job.id} job={job} />)}
          </div>
        )}

        <div className="mt-10 bg-green-50 border border-green-200 rounded-2xl p-6 flex flex-col sm:flex-row items-start sm:items-center gap-4 justify-between">
          <div className="flex items-start gap-3">
            <Bell className="w-6 h-6 text-green-700 shrink-0 mt-0.5" />
            <div>
              <p className="font-semibold text-slate-900">Get new jobs by email</p>
              <p className="text-sm text-slate-600">Search for what you want, then tap “Email me new jobs like these”.</p>
            </div>
          </div>
          <Link href="/jobs" className="inline-flex items-center gap-2 bg-green-600 hover:bg-green-500 text-white px-5 py-2.5 rounded-xl font-medium text-sm">
            Start searching <ArrowRight className="w-4 h-4" />
          </Link>
        </div>
      </section>
    </div>
  );
}
