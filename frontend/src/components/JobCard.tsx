'use client';
import Link from 'next/link';
import { MapPin, Clock, Bookmark, BookmarkCheck, ExternalLink } from 'lucide-react';
import { Job } from '@/types';

interface JobCardProps {
  job: Job;
  isSaved?: boolean;
  onSave?: (jobId: number) => void;
}

const SOURCE_LABELS: Record<string, { label: string; color: string }> = {
  brightermonday_ug: { label: 'BrighterMonday',  color: 'bg-blue-100 text-blue-700' },
  brightermonday_ke: { label: 'BrighterMonday KE', color: 'bg-blue-100 text-blue-700' },
  reliefweb_ug:      { label: 'ReliefWeb',        color: 'bg-purple-100 text-purple-700' },
  reliefweb_ke:      { label: 'ReliefWeb KE',     color: 'bg-purple-100 text-purple-700' },
  reliefweb_tz:      { label: 'ReliefWeb TZ',     color: 'bg-violet-100 text-violet-700' },
  newvision_ug:      { label: 'New Vision',        color: 'bg-orange-100 text-orange-700' },
  jobweb_ug:         { label: 'Jobweb Uganda',     color: 'bg-teal-100 text-teal-700' },
  ngorecruitment:    { label: 'NGO Recruitment',   color: 'bg-lime-100 text-lime-700' },
  unjobs_ug:         { label: 'UN Jobs',           color: 'bg-sky-100 text-sky-700' },
  csc_ug:            { label: 'Govt Jobs UG',      color: 'bg-amber-100 text-amber-700' },
  dailymonitor_ug:   { label: 'DevNetJobs',        color: 'bg-rose-100 text-rose-700' },
  myjobs_ug:         { label: 'Fuzu Uganda',       color: 'bg-indigo-100 text-indigo-700' },
  fuzu_ke:           { label: 'Fuzu Kenya',        color: 'bg-indigo-100 text-indigo-700' },
  test:              { label: 'Sample',            color: 'bg-gray-100 text-gray-600' },
};

const JOB_TYPE_COLORS: Record<string, string> = {
  'Full-time': 'bg-green-100 text-green-700',
  'Part-time': 'bg-yellow-100 text-yellow-700',
  'Contract':  'bg-pink-100 text-pink-700',
  'Internship':'bg-cyan-100 text-cyan-700',
};

function timeAgo(dateStr: string | null): string {
  if (!dateStr) return '';
  const diff = Date.now() - new Date(dateStr).getTime();
  const days = Math.floor(diff / 86400000);
  if (days === 0) return 'Today';
  if (days === 1) return 'Yesterday';
  if (days < 7) return `${days}d ago`;
  if (days < 30) return `${Math.floor(days / 7)}w ago`;
  return `${Math.floor(days / 30)}mo ago`;
}

function CompanyInitial({ company }: { company: string | null }) {
  const letter = (company || '?')[0].toUpperCase();
  const colors = ['bg-green-500', 'bg-blue-500', 'bg-purple-500', 'bg-pink-500', 'bg-orange-500', 'bg-cyan-500'];
  const color = colors[letter.charCodeAt(0) % colors.length];
  return (
    <div className={`${color} w-10 h-10 rounded-lg flex items-center justify-center text-white font-bold text-sm shrink-0`}>
      {letter}
    </div>
  );
}

export default function JobCard({ job, isSaved = false, onSave }: JobCardProps) {
  const source = SOURCE_LABELS[job.source] ?? { label: job.source, color: 'bg-gray-100 text-gray-600' };
  const typeColor = JOB_TYPE_COLORS[job.job_type ?? ''] ?? 'bg-slate-100 text-slate-600';

  return (
    <div className="bg-white rounded-xl border border-slate-200 p-4 hover:border-green-300 hover:shadow-sm transition-all group">
      <div className="flex items-start gap-3">
        <CompanyInitial company={job.company} />

        <div className="flex-1 min-w-0">
          {/* Title */}
          <Link href={`/jobs/${job.id}`}>
            <h3 className="font-semibold text-slate-900 group-hover:text-green-700 transition-colors line-clamp-2 leading-snug">
              {job.title}
            </h3>
          </Link>

          {/* Company */}
          <p className="text-sm text-slate-600 mt-0.5">{job.company || 'Unknown Company'}</p>

          {/* Chips */}
          <div className="flex flex-wrap items-center gap-1.5 mt-2">
            {job.location && (
              <span className="flex items-center gap-1 text-xs text-slate-500">
                <MapPin className="w-3 h-3" />
                {job.location}
              </span>
            )}
            {job.job_type && (
              <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${typeColor}`}>
                {job.job_type}
              </span>
            )}
            <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${source.color}`}>
              {source.label}
            </span>
          </div>

          {/* Description preview */}
          {job.description && (
            <p className="text-xs text-slate-500 mt-2 line-clamp-2 leading-relaxed">
              {job.description}
            </p>
          )}
        </div>

        {/* Right side */}
        <div className="flex flex-col items-end gap-2 shrink-0">
          <span className="flex items-center gap-1 text-xs text-slate-400">
            <Clock className="w-3 h-3" />
            {timeAgo(job.pub_date)}
          </span>

          <div className="flex items-center gap-1">
            {onSave && (
              <button
                onClick={() => onSave(job.id)}
                className="p-1.5 rounded-lg text-slate-400 hover:text-green-600 hover:bg-green-50 transition-colors"
                title={isSaved ? 'Unsave job' : 'Save job'}
              >
                {isSaved
                  ? <BookmarkCheck className="w-4 h-4 text-green-600" />
                  : <Bookmark className="w-4 h-4" />
                }
              </button>
            )}
            <a
              href={job.link}
              target="_blank"
              rel="noopener noreferrer"
              className="p-1.5 rounded-lg text-slate-400 hover:text-blue-600 hover:bg-blue-50 transition-colors"
              title="Open original listing"
            >
              <ExternalLink className="w-4 h-4" />
            </a>
          </div>
        </div>
      </div>
    </div>
  );
}
