import type { Metadata } from 'next';
import './globals.css';
import { AuthProvider } from '@/lib/auth';
import Navbar from '@/components/Navbar';

import ErrorBoundary from '@/components/ErrorBoundary';

export const metadata: Metadata = {
  title: { default: 'JobScout Uganda', template: '%s | JobScout Uganda' },
  description: 'Find jobs in Uganda from BrighterMonday, ReliefWeb, UN Jobs, New Vision and more. One platform for all Uganda job listings.',
  keywords: ['Uganda jobs', 'Kampala jobs', 'East Africa jobs', 'NGO jobs Uganda', 'tech jobs Uganda'],
  openGraph: {
    type: 'website',
    locale: 'en_UG',
    url: 'https://jobscout.ug',
    siteName: 'JobScout Uganda',
    title: 'JobScout Uganda — All Uganda Jobs in One Place',
    description: 'Find jobs in Uganda from BrighterMonday, ReliefWeb, UN Jobs and more.',
  },
  twitter: { card: 'summary', title: 'JobScout Uganda', description: 'All Uganda jobs in one place.' },
  robots: { index: true, follow: true },
};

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
            © {new Date().getFullYear()} JobScout UG · Jobs aggregated from BrighterMonday, ReliefWeb &amp; New Vision
          </footer>
        </AuthProvider>
      </body>
    </html>
  );
}
