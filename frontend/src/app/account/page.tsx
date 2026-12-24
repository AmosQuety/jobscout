'use client';
import { useState } from 'react';
import { Loader2, User as UserIcon } from 'lucide-react';
import api, { errorMessage } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { useRequireAuth } from '@/lib/useRequireAuth';
import { inputClass, Notice } from '@/components/AuthCard';
import Spinner from '@/components/Spinner';

const button = 'bg-green-600 hover:bg-green-500 disabled:opacity-60 text-white px-4 py-2 rounded-xl font-medium text-sm flex items-center gap-2';

export default function AccountPage() {
  const { ready } = useRequireAuth();
  const { user, setUser } = useAuth();
  const [names, setNames] = useState<{ first_name: string; last_name: string } | null>(null);
  const [pw, setPw] = useState({ current_password: '', password: '' });
  const [deletePw, setDeletePw] = useState('');
  const [status, setStatus] = useState<{ section: string; kind: 'error' | 'success'; text: string } | null>(null);
  const [busy, setBusy] = useState('');

  if (!ready || !user) return <Spinner />;
  const form = names ?? { first_name: user.first_name, last_name: user.last_name };

  const run = async (section: string, fn: () => Promise<string>) => {
    setBusy(section);
    setStatus(null);
    try {
      setStatus({ section, kind: 'success', text: await fn() });
    } catch (err) {
      setStatus({ section, kind: 'error', text: errorMessage(err) });
    } finally {
      setBusy('');
    }
  };

  const msg = (section: string) =>
    status?.section === section ? <Notice kind={status.kind}>{status.text}</Notice> : null;

  return (
    <div className="max-w-xl mx-auto px-4 py-8 space-y-6">
      <div className="flex items-center gap-2">
        <UserIcon className="w-5 h-5 text-green-600" />
        <h1 className="text-xl font-bold text-slate-900">Your account</h1>
      </div>

      <section className="bg-white rounded-2xl border border-slate-200 p-6">
        <h2 className="font-semibold text-slate-900 mb-1">Profile</h2>
        <p className="text-sm text-slate-500 mb-4">{user.email}</p>
        {msg('profile')}
        <form
          className="grid sm:grid-cols-2 gap-3"
          onSubmit={(e) => {
            e.preventDefault();
            run('profile', async () => {
              const { data } = await api.put('/auth/profile', form);
              setUser(data.user);
              return 'Saved.';
            });
          }}
        >
          <label className="block"><span className="text-sm text-slate-700 mb-1 block">First name</span>
            <input required value={form.first_name} onChange={(e) => setNames({ ...form, first_name: e.target.value })} className={inputClass} /></label>
          <label className="block"><span className="text-sm text-slate-700 mb-1 block">Last name</span>
            <input required value={form.last_name} onChange={(e) => setNames({ ...form, last_name: e.target.value })} className={inputClass} /></label>
          <div className="sm:col-span-2"><button disabled={busy === 'profile'} className={button}>
            {busy === 'profile' && <Loader2 className="w-4 h-4 animate-spin" />} Save</button></div>
        </form>
      </section>

      <section className="bg-white rounded-2xl border border-slate-200 p-6">
        <h2 className="font-semibold text-slate-900 mb-4">Change password</h2>
        {msg('password')}
        <form
          className="space-y-3"
          onSubmit={(e) => {
            e.preventDefault();
            run('password', async () => {
              await api.put('/auth/profile', pw);
              setPw({ current_password: '', password: '' });
              return 'Password changed.';
            });
          }}
        >
          <label className="block"><span className="text-sm text-slate-700 mb-1 block">Current password</span>
            <input type="password" required autoComplete="current-password" value={pw.current_password}
              onChange={(e) => setPw({ ...pw, current_password: e.target.value })} className={inputClass} /></label>
          <label className="block"><span className="text-sm text-slate-700 mb-1 block">New password (8+ characters)</span>
            <input type="password" required minLength={8} autoComplete="new-password" value={pw.password}
              onChange={(e) => setPw({ ...pw, password: e.target.value })} className={inputClass} /></label>
          <button disabled={busy === 'password'} className={button}>
            {busy === 'password' && <Loader2 className="w-4 h-4 animate-spin" />} Change password</button>
        </form>
      </section>

      <section className="bg-white rounded-2xl border border-red-200 p-6">
        <h2 className="font-semibold text-red-700 mb-1">Delete account</h2>
        <p className="text-sm text-slate-500 mb-4">This removes your account, saved jobs, applications and alerts for good.</p>
        {msg('delete')}
        <form
          className="flex flex-col sm:flex-row gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            if (!window.confirm('Delete your JobScout account and everything in it?')) return;
            run('delete', async () => {
              await api.delete('/auth/profile', { data: { password: deletePw } });
              localStorage.clear();
              window.location.href = '/';
              return 'Deleted.';
            });
          }}
        >
          <input type="password" required placeholder="Your password" aria-label="Your password" value={deletePw}
            onChange={(e) => setDeletePw(e.target.value)} className={inputClass} />
          <button disabled={busy === 'delete'} className="bg-red-600 hover:bg-red-500 text-white px-4 py-2 rounded-xl text-sm font-medium shrink-0">
            Delete account</button>
        </form>
      </section>
    </div>
  );
}
