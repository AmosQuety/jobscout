'use client';
import Link from 'next/link';
import { MapPin, Clock, Bookmark, BookmarkCheck, ExternalLink, Wifi, CheckCircle2, Star } from 'lucide-react';
import { Job } from '@/types';
import { JOB_TYPE_COLORS, timeAgo } from '@/lib/format';

interface JobCardProps {
  job: Job;
  isSaved?: boolean;
  onSave?: (jobId: number) => void;
}

function CompanyInitial({ company }: { company: string | null }) {
  const letter = (company || '?').trim()[0]?.toUpperCase() || '?';
  const colors = ['bg-green-500', 'bg-blue-500', 'bg-purple-500', 'bg-pink-500', 'bg-orange-500', 'bg-cyan-500'];
  const color = colors[letter.charCodeAt(0) % colors.length];
  return (
    <div aria-hidden className={`${color} w-10 h-10 rounded-lg flex items-center justify-center text-white font-bold text-sm shrink-0`}>
      {letter}
    </div>
  );
}

export default function JobCard({ job, isSaved = false, onSave }: JobCardProps) {
  const typeColor = JOB_TYPE_COLORS[job.job_type ?? ''] ?? 'bg-slate-100 text-slate-600';

  return (
    <article className={`bg-white rounded-xl border p-4 hover:border-green-300 hover:shadow-sm transition-all group ${job.is_featured ? 'border-amber-300' : 'border-slate-200'}`}>
      <div className="flex items-start gap-3">
        <CompanyInitial company={job.company} />

        <div className="flex-1 min-w-0">
          <Link href={`/jobs/${job.id}`} className="block">
            <h3 className="font-semibold text-slate-900 group-hover:text-green-700 transition-colors line-clamp-2 leading-snug">
              {job.is_featured && <Star className="inline w-3.5 h-3.5 text-amber-500 mr-1 -mt-0.5" aria-label="Featured" />}
              {job.title}
            </h3>
          </Link>

          <p className="text-sm text-slate-600 mt-0.5">{job.company || 'Company not listed'}</p>

          <div className="flex flex-wrap items-center gap-1.5 mt-2">
            {job.location && (
              <span className="flex items-center gap-1 text-xs text-slate-500">
                <MapPin className="w-3 h-3" />
                {job.location}
              </span>
            )}
            {job.is_remote && (
              <span className="flex items-center gap-1 text-xs px-2 py-0.5 rounded-full font-medium bg-sky-100 text-sky-700">
                <Wifi className="w-3 h-3" /> Remote
              </span>
            )}
            {job.job_type && (
              <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${typeColor}`}>{job.job_type}</span>
            )}
            <span className="text-xs px-2 py-0.5 rounded-full font-medium bg-slate-100 text-slate-600">
              via {job.source_label || job.source}
            </span>
            {job.is_applied && (
              <span className="flex items-center gap-1 text-xs px-2 py-0.5 rounded-full font-medium bg-blue-100 text-blue-700">
                <CheckCircle2 className="w-3 h-3" /> Applied
              </span>
            )}
          </div>

          {job.description && (
            <p className="text-xs text-slate-500 mt-2 line-clamp-2 leading-relaxed">{job.description}</p>
          )}
        </div>

        <div className="flex flex-col items-end gap-2 shrink-0">
          <span className="flex items-center gap-1 text-xs text-slate-400 whitespace-nowrap">
            <Clock className="w-3 h-3" />
            {timeAgo(job.pub_date, true)}
          </span>

          <div className="flex items-center gap-1">
            {onSave && (
              <button
                onClick={() => onSave(job.id)}
                className="p-1.5 rounded-lg text-slate-400 hover:text-green-600 hover:bg-green-50 transition-colors"
                title={isSaved ? 'Remove from saved' : 'Save job'}
                aria-label={isSaved ? 'Remove from saved' : 'Save job'}
                aria-pressed={isSaved}
              >
                {isSaved ? <BookmarkCheck className="w-4 h-4 text-green-600" /> : <Bookmark className="w-4 h-4" />}
              </button>
            )}
            <a
              href={job.link}
              target="_blank"
              rel="noopener noreferrer nofollow"
              className="p-1.5 rounded-lg text-slate-400 hover:text-blue-600 hover:bg-blue-50 transition-colors"
              title="Open the original listing"
              aria-label="Open the original listing"
            >
              <ExternalLink className="w-4 h-4" />
            </a>
          </div>
        </div>
      </div>
    </article>
  );
}
