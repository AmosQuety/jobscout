import type { Metadata, Viewport } from 'next';
import './globals.css';
import { AuthProvider } from '@/lib/auth';
import Navbar from '@/components/Navbar';

import ErrorBoundary from '@/components/ErrorBoundary';

const siteUrl = process.env.NEXT_PUBLIC_SITE_URL || 'http://localhost:3000';

export const metadata: Metadata = {
  metadataBase: new URL(siteUrl),
  title: { default: 'JobScout Uganda', template: '%s | JobScout Uganda' },
  description: 'Find jobs in Uganda and East Africa from UN agencies, NGOs, job boards and company career pages, with email alerts and an application tracker.',
  keywords: ['Uganda jobs', 'Kampala jobs', 'East Africa jobs', 'NGO jobs Uganda', 'tech jobs Uganda'],
  openGraph: {
    type: 'website',
    locale: 'en_UG',
    url: siteUrl,
    siteName: 'JobScout Uganda',
    title: 'JobScout Uganda — All Uganda Jobs in One Place',
    description: 'Jobs from UN agencies, NGOs, job boards and company career pages.',
  },
  twitter: { card: 'summary', title: 'JobScout Uganda', description: 'All Uganda jobs in one place.' },
  robots: { index: true, follow: true },
};

export const viewport: Viewport = { width: 'device-width', initialScale: 1, themeColor: '#0f172a' };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="antialiased bg-slate-50 min-h-screen">
        <AuthProvider>
          <Navbar />
          <ErrorBoundary>
            <main>{children}</main>
          </ErrorBoundary>
          <footer className="border-t border-slate-200 bg-white mt-16 py-8 text-center text-sm text-slate-500">
            © {new Date().getFullYear()} JobScout · Listings belong to their publishers; we link to each original post.
            <span className="block mt-1">Never pay anyone to apply for a job.</span>
          </footer>
        </AuthProvider>
      </body>
    </html>
  );
}
