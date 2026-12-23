import { ReactNode } from 'react';
import { Briefcase } from 'lucide-react';

export const inputClass =
  'w-full border border-slate-200 rounded-xl px-3 py-2.5 text-sm text-slate-900 outline-none focus:border-green-400 transition-colors';
export const primaryButton =
  'w-full bg-green-600 hover:bg-green-500 disabled:opacity-60 text-white py-2.5 rounded-xl font-medium text-sm transition-colors flex items-center justify-center gap-2';

export default function AuthCard({ title, subtitle, children, footer }: {
  title: string; subtitle?: string; children: ReactNode; footer?: ReactNode;
}) {
  return (
    <div className="min-h-[80vh] flex items-center justify-center px-4 py-10">
      <div className="w-full max-w-sm">
        <div className="text-center mb-8">
          <div className="inline-flex items-center justify-center w-12 h-12 bg-green-600 rounded-2xl mb-4">
            <Briefcase className="w-6 h-6 text-white" />
          </div>
          <h1 className="text-2xl font-bold text-slate-900">{title}</h1>
          {subtitle && <p className="text-slate-500 text-sm mt-1">{subtitle}</p>}
        </div>
        <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm">{children}</div>
        {footer && <div className="text-center text-sm text-slate-500 mt-4">{footer}</div>}
      </div>
    </div>
  );
}

export function Notice({ kind, children }: { kind: 'error' | 'success'; children: ReactNode }) {
  const style = kind === 'error'
    ? 'bg-red-50 border-red-200 text-red-700'
    : 'bg-green-50 border-green-200 text-green-800';
  return <div role={kind === 'error' ? 'alert' : 'status'} className={`border text-sm rounded-lg px-3 py-2 mb-4 ${style}`}>{children}</div>;
}
