'use client';
import { useState } from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { Briefcase, LogIn, UserPlus, LogOut, User, Menu, X } from 'lucide-react';
import { useAuth } from '@/lib/auth';

export default function Navbar() {
  const { user, logout, isAuthenticated } = useAuth();
  const pathname = usePathname();
  const [open, setOpen] = useState(false);

  const links = [
    { href: '/jobs', label: 'Browse Jobs', show: true },
    { href: '/saved', label: 'Saved', show: isAuthenticated },
    { href: '/applications', label: 'Applications', show: isAuthenticated },
    { href: '/alerts', label: 'Alerts', show: isAuthenticated },
    { href: '/admin', label: 'Admin', show: !!user?.is_admin },
  ].filter((l) => l.show);

  const linkClass = (href: string) =>
    `text-sm font-medium transition-colors ${pathname === href || pathname.startsWith(href + '/') ? 'text-white' : 'text-slate-300 hover:text-white'}`;

  return (
    <nav className="bg-slate-900 border-b border-slate-800 sticky top-0 z-50">
      <div className="max-w-6xl mx-auto px-4 h-14 flex items-center justify-between gap-4">
        <Link href="/" className="flex items-center gap-2 text-white font-bold text-lg shrink-0" onClick={() => setOpen(false)}>
          <Briefcase className="w-5 h-5 text-green-400" />
          JobScout
        </Link>

        <div className="hidden md:flex items-center gap-6">
          {links.map((l) => (
            <Link key={l.href} href={l.href} className={linkClass(l.href)}>{l.label}</Link>
          ))}
        </div>

        <div className="hidden md:flex items-center gap-3">
          {isAuthenticated ? (
            <>
              <Link href="/account" className="flex items-center gap-1.5 text-sm text-slate-300 hover:text-white">
                <User className="w-4 h-4" />
                {user?.first_name}
              </Link>
              <button onClick={logout} className="flex items-center gap-1.5 text-sm text-slate-300 hover:text-white transition-colors">
                <LogOut className="w-4 h-4" />
                Log out
              </button>
            </>
          ) : (
            <>
              <Link href="/login" className="flex items-center gap-1.5 text-sm text-slate-300 hover:text-white transition-colors">
                <LogIn className="w-4 h-4" />
                Log in
              </Link>
              <Link href="/signup" className="flex items-center gap-1.5 text-sm bg-green-600 hover:bg-green-500 text-white px-3 py-1.5 rounded-md transition-colors">
                <UserPlus className="w-4 h-4" />
                Sign up
              </Link>
            </>
          )}
        </div>

        <button
          className="md:hidden text-slate-200 p-2 -mr-2"
          onClick={() => setOpen((v) => !v)}
          aria-label={open ? 'Close menu' : 'Open menu'}
          aria-expanded={open}
        >
          {open ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
        </button>
      </div>

      {open && (
        <div className="md:hidden border-t border-slate-800 px-4 py-3 space-y-3" onClick={() => setOpen(false)}>
          {links.map((l) => (
            <Link key={l.href} href={l.href} className={`block ${linkClass(l.href)}`}>{l.label}</Link>
          ))}
          <div className="border-t border-slate-800 pt-3 flex gap-4">
            {isAuthenticated ? (
              <>
                <Link href="/account" className="text-sm text-slate-300">Account</Link>
                <button onClick={logout} className="text-sm text-slate-300">Log out</button>
              </>
            ) : (
              <>
                <Link href="/login" className="text-sm text-slate-300">Log in</Link>
                <Link href="/signup" className="text-sm text-green-400 font-medium">Sign up</Link>
              </>
            )}
          </div>
        </div>
      )}
    </nav>
  );
}
