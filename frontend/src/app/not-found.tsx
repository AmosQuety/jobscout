'use client';
import Link from 'next/link';

export default function NotFound() {
  return (
    <div className="min-h-[60vh] flex flex-col items-center justify-center p-4">
      <div className="bg-slate-100 p-8 rounded-2xl w-full max-w-md text-center border border-slate-200">
        <h1 className="text-6xl font-black text-green-600 mb-4">404</h1>
        <h2 className="text-2xl font-bold text-slate-800 mb-4">Page not found</h2>
        <p className="text-slate-500 mb-8">
          The job or page you are looking for doesn&apos;t exist or has been removed.
        </p>
        <Link
          href="/jobs"
          className="inline-block bg-green-600 text-white font-medium px-6 py-3 rounded-xl hover:bg-green-700 transition"
        >
          Browse All Jobs
        </Link>
      </div>
    </div>
  );
}
