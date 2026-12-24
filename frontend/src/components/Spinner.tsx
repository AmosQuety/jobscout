import { Loader2 } from 'lucide-react';

export default function Spinner({ className = 'py-20' }: { className?: string }) {
  return (
    <div className={`flex justify-center ${className}`} role="status" aria-label="Loading">
      <Loader2 className="w-7 h-7 text-green-600 animate-spin" />
    </div>
  );
}
