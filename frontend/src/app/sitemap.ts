import type { MetadataRoute } from 'next';

const SITE = process.env.NEXT_PUBLIC_SITE_URL || 'http://localhost:3000';
const API = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:5000';

export const revalidate = 3600;

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const pages: MetadataRoute.Sitemap = [
    { url: `${SITE}/`, changeFrequency: 'hourly', priority: 1 },
    { url: `${SITE}/jobs`, changeFrequency: 'hourly', priority: 0.9 },
  ];
  try {
    for (let page = 1; page <= 5; page++) {
      const res = await fetch(`${API}/api/v1/jobs?per_page=100&page=${page}`, { next: { revalidate } });
      if (!res.ok) break;
      const data = await res.json();
      for (const job of data.jobs ?? []) {
        pages.push({ url: `${SITE}/jobs/${job.id}`, lastModified: job.pub_date ?? undefined, priority: 0.6 });
      }
      if (!data.pagination?.has_next) break;
    }
  } catch {
    // The API may not be reachable at build time; the sitemap is rebuilt later.
  }
  return pages;
}
