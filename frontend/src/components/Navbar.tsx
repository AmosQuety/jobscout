'use client';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { Briefcase, Bookmark, ClipboardList, LogIn, UserPlus, LogOut, User } from 'lucide-react';
import { useAuth } from '@/lib/auth';

export default function Navbar() {
  const { user, logout, isAuthenticated } = useAuth();
  const pathname = usePathname();

  const navLink = (href: string, label: string) => (
    <Link
      href={href}
      className={`text-sm font-medium transition-colors ${
        pathname === href
          ? 'text-white'
          : 'text-slate-300 hover:text-white'
      }`}
    >
      {label}
    </Link>
  );

  return (
    <nav className="bg-slate-900 border-b border-slate-800 sticky top-0 z-50">
      <div className="max-w-6xl mx-auto px-4 h-14 flex items-center justify-between">
        {/* Logo */}
        <Link href="/" className="flex items-center gap-2 text-white font-bold text-lg">
          <Briefcase className="w-5 h-5 text-green-400" />
          JobScout <span className="text-green-400">UG</span>
        </Link>

        {/* Nav links */}
        <div className="flex items-center gap-6">
          {navLink('/jobs', 'Browse Jobs')}
          {isAuthenticated && navLink('/saved', 'Saved')}
          {isAuthenticated && navLink('/applications', 'Applications')}
        </div>

        {/* Auth */}
        <div className="flex items-center gap-3">
          {isAuthenticated ? (
            <>
              <span className="flex items-center gap-1.5 text-sm text-slate-300">
                <User className="w-4 h-4" />
                {user?.first_name}
              </span>
              <button
                onClick={logout}
                className="flex items-center gap-1.5 text-sm text-slate-300 hover:text-white transition-colors"
              >
                <LogOut className="w-4 h-4" />
                Logout
              </button>
            </>
          ) : (
            <>
              <Link
                href="/login"
                className="flex items-center gap-1.5 text-sm text-slate-300 hover:text-white transition-colors"
              >
                <LogIn className="w-4 h-4" />
                Login
              </Link>
              <Link
                href="/signup"
                className="flex items-center gap-1.5 text-sm bg-green-600 hover:bg-green-500 text-white px-3 py-1.5 rounded-md transition-colors"
              >
                <UserPlus className="w-4 h-4" />
                Sign Up
              </Link>
            </>
          )}
        </div>
      </div>
    </nav>
  );
}
