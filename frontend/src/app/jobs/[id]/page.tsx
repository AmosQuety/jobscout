import type { Metadata } from 'next';
import JobDetailClient from './JobDetailClient';

const API = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:5000';

interface PreviewJob {
  title: string;
  company: string | null;
  location: string | null;
  description: string | null;
}

async function fetchPreview(id: string): Promise<PreviewJob | null> {
  if (!/^\d+$/.test(id)) return null;
  try {
    const res = await fetch(`${API}/api/v1/jobs/${id}?preview=1`, { next: { revalidate: 600 } });
    if (!res.ok) return null;
    return (await res.json()) as PreviewJob;
  } catch {
    return null;
  }
}

// Gives shared links (WhatsApp, LinkedIn, X) a proper title and summary.
export async function generateMetadata({ params }: { params: Promise<{ id: string }> }): Promise<Metadata> {
  const { id } = await params;
  const job = await fetchPreview(id);
  if (!job) return { title: 'Job' };
  const title = job.company ? `${job.title} at ${job.company}` : job.title;
  const description = [job.location, (job.description || '').replace(/\s+/g, ' ').slice(0, 160)]
    .filter(Boolean).join(' · ');
  return {
    title,
    description,
    openGraph: { title, description, type: 'article' },
    twitter: { card: 'summary', title, description },
    alternates: { canonical: `/jobs/${id}` },
  };
}

export default function JobDetailPage() {
  return <JobDetailClient />;
}
