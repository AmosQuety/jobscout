export function timeAgo(dateStr: string | null | undefined, short = false): string {
  if (!dateStr) return '';
  const diff = Date.now() - new Date(dateStr).getTime();
  const days = Math.floor(diff / 86400000);
  if (days <= 0) return 'Today';
  if (days === 1) return 'Yesterday';
  if (days < 7) return short ? `${days}d ago` : `${days} days ago`;
  if (days < 30) {
    const w = Math.floor(days / 7);
    return short ? `${w}w ago` : `${w} week${w > 1 ? 's' : ''} ago`;
  }
  const m = Math.floor(days / 30);
  return short ? `${m}mo ago` : `${m} month${m > 1 ? 's' : ''} ago`;
}

export function formatDate(dateStr: string | null | undefined): string {
  if (!dateStr) return '';
  return new Date(dateStr).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' });
}

/** Days until a date, or null. Negative when it has passed. */
export function daysUntil(dateStr: string | null | undefined): number | null {
  if (!dateStr) return null;
  return Math.ceil((new Date(dateStr).getTime() - Date.now()) / 86400000);
}

export const COUNTRY_NAMES: Record<string, string> = {
  UG: 'Uganda',
  KE: 'Kenya',
  TZ: 'Tanzania',
  RW: 'Rwanda',
};

export const JOB_TYPE_COLORS: Record<string, string> = {
  'Full-time': 'bg-green-100 text-green-700',
  'Part-time': 'bg-yellow-100 text-yellow-700',
  Contract: 'bg-pink-100 text-pink-700',
  Internship: 'bg-cyan-100 text-cyan-700',
  Consultancy: 'bg-indigo-100 text-indigo-700',
  Volunteer: 'bg-orange-100 text-orange-700',
};

export const APPLICATION_STATUSES = [
  'saved', 'applied', 'interviewing', 'offer', 'accepted', 'rejected', 'withdrawn',
] as const;

export const STATUS_STYLES: Record<string, string> = {
  saved: 'bg-slate-100 text-slate-700',
  applied: 'bg-blue-100 text-blue-700',
  interviewing: 'bg-yellow-100 text-yellow-800',
  offer: 'bg-emerald-100 text-emerald-700',
  accepted: 'bg-green-100 text-green-700',
  rejected: 'bg-red-100 text-red-700',
  withdrawn: 'bg-slate-200 text-slate-600',
};

export const capitalize = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

/** Search filters as readable chips, e.g. for alert names. */
export function describeFilters(filters: Record<string, string | boolean | undefined>): string[] {
  const out: string[] = [];
  if (filters.search) out.push(`“${filters.search}”`);
  if (filters.job_type) out.push(String(filters.job_type));
  if (filters.location) out.push(String(filters.location));
  if (filters.country) out.push(COUNTRY_NAMES[String(filters.country)] ?? String(filters.country));
  if (filters.remote) out.push('Remote');
  if (filters.source) out.push(`from ${filters.source}`);
  return out;
}
