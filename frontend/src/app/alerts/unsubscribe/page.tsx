'use client';
import { Suspense, useEffect, useState } from 'react';
import Link from 'next/link';
import { useSearchParams } from 'next/navigation';
import api, { errorMessage } from '@/lib/api';
import AuthCard, { Notice } from '@/components/AuthCard';
import Spinner from '@/components/Spinner';

function Unsubscribe() {
  const token = useSearchParams().get('token') ?? '';
  const [state, setState] = useState<{ ok?: string; error?: string }>({});

  useEffect(() => {
    if (!token) return;
    api.post('/alerts/unsubscribe', { token })
      .then((r) => setState({ ok: r.data.message }))
      .catch((err) => setState({ error: errorMessage(err) }));
  }, [token]);

  if (!token) return <Notice kind="error">This link is incomplete.</Notice>;
  if (state.ok) return <Notice kind="success">{state.ok}. You won&apos;t get more emails for it.</Notice>;
  if (state.error) return <Notice kind="error">{state.error}</Notice>;
  return <Spinner className="py-6" />;
}

export default function UnsubscribePage() {
  return (
    <AuthCard title="Stop a job alert"
      footer={<Link href="/alerts" className="text-green-600 hover:underline">Manage all alerts</Link>}>
      <Suspense>
        <Unsubscribe />
      </Suspense>
    </AuthCard>
  );
}
