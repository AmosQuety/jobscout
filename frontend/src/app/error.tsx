'use client';
import { useEffect } from 'react';
import Link from 'next/link';

export default function Error({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    // Optionally log the error to an error reporting service like Sentry
    console.error(error);
  }, [error]);

  return (
    <div className="min-h-[60vh] flex flex-col items-center justify-center p-4">
      <div className="bg-slate-100 p-8 rounded-2xl w-full max-w-md text-center border border-slate-200">
        <div className="text-red-500 mb-4">
          <svg className="w-16 h-16 mx-auto" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
          </svg>
        </div>
        <h2 className="text-2xl font-bold text-slate-800 mb-4">System Error</h2>
        <p className="text-slate-500 mb-8">
          We're sorry, but something went wrong. Our team has been notified.
        </p>
        <div className="flex flex-col sm:flex-row gap-3 justify-center">
          <button
            onClick={() => reset()}
            className="bg-slate-800 text-white font-medium px-6 py-3 rounded-xl hover:bg-slate-700 transition"
          >
            Try Again
          </button>
          <Link
            href="/jobs"
            className="bg-green-600 text-white font-medium px-6 py-3 rounded-xl hover:bg-green-700 transition"
          >
            Go to Jobs
          </Link>
        </div>
      </div>
    </div>
  );
}
