'use client';
import { Suspense, useState } from 'react';
import Link from 'next/link';
import { useSearchParams } from 'next/navigation';
import { Loader2 } from 'lucide-react';
import api, { errorMessage } from '@/lib/api';
import AuthCard, { inputClass, Notice, primaryButton } from '@/components/AuthCard';

function ResetForm() {
  const token = useSearchParams().get('token') ?? '';
  const [password, setPassword] = useState('');
  const [confirm, setConfirm] = useState('');
  const [done, setDone] = useState(false);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (password.length < 8) return setError('Use at least 8 characters.');
    if (password !== confirm) return setError('The two passwords don\u2019t match.');
    setLoading(true);
    setError('');
    try {
      await api.post('/auth/reset-password', { token, password });
      setDone(true);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  if (!token) {
    return <Notice kind="error">This link is missing its code. Ask for a new reset email.</Notice>;
  }
  if (done) {
    return (
      <>
        <Notice kind="success">Your password is updated.</Notice>
        <Link href="/login" className={primaryButton}>Log in</Link>
      </>
    );
  }
  return (
    <form onSubmit={submit} className="space-y-4">
      {error && <Notice kind="error">{error}</Notice>}
      <label className="block">
        <span className="text-sm font-medium text-slate-700 mb-1 block">New password</span>
        <input type="password" required autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} className={inputClass} />
      </label>
      <label className="block">
        <span className="text-sm font-medium text-slate-700 mb-1 block">Type it again</span>
        <input type="password" required autoComplete="new-password" value={confirm} onChange={(e) => setConfirm(e.target.value)} className={inputClass} />
      </label>
      <button type="submit" disabled={loading} className={primaryButton}>
        {loading && <Loader2 className="w-4 h-4 animate-spin" />} Save new password
      </button>
    </form>
  );
}

export default function ResetPasswordPage() {
  return (
    <AuthCard title="Choose a new password"
      footer={<Link href="/forgot-password" className="text-green-600 hover:underline">Need a new link?</Link>}>
      <Suspense>
        <ResetForm />
      </Suspense>
    </AuthCard>
  );
}
