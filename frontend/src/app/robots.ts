import type { MetadataRoute } from 'next';

const SITE = process.env.NEXT_PUBLIC_SITE_URL || 'http://localhost:3000';

export default function robots(): MetadataRoute.Robots {
  return {
    rules: {
      userAgent: '*',
      allow: '/',
      disallow: ['/account', '/admin', '/alerts', '/applications', '/saved', '/reset-password'],
    },
    sitemap: `${SITE}/sitemap.xml`,
  };
}
