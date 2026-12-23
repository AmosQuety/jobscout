'use client';
import { useState } from 'react';
import Link from 'next/link';
import { Loader2 } from 'lucide-react';
import api, { errorMessage } from '@/lib/api';
import AuthCard, { inputClass, Notice, primaryButton } from '@/components/AuthCard';

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState('');
  const [sent, setSent] = useState(false);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError('');
    try {
      await api.post('/auth/forgot-password', { email });
      setSent(true);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthCard title="Reset your password" subtitle="We'll email you a link to choose a new one"
      footer={<Link href="/login" className="text-green-600 hover:underline font-medium">Back to log in</Link>}>
      {sent ? (
        <Notice kind="success">If {email} has an account, a reset link is on its way. It works for one hour.</Notice>
      ) : (
        <form onSubmit={submit} className="space-y-4">
          {error && <Notice kind="error">{error}</Notice>}
          <label className="block">
            <span className="text-sm font-medium text-slate-700 mb-1 block">Email</span>
            <input type="email" required autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} className={inputClass} />
          </label>
          <button type="submit" disabled={loading} className={primaryButton}>
            {loading && <Loader2 className="w-4 h-4 animate-spin" />} Send reset link
          </button>
        </form>
      )}
    </AuthCard>
  );
}
