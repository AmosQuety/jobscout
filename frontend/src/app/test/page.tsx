'use client';
import { useEffect, useState } from 'react';
import axios from 'axios';

export default function TestAPIPage() {
  const [data, setData] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    axios.get('http://localhost:5000/api/v1/jobs')
      .then(res => setData(res.data))
      .catch(err => setError(err.message));
  }, []);

  return (
    <div className="p-10">
      <h1 className="text-2xl font-bold mb-4">API Test</h1>
      {error && <div className="text-red-500 mb-4">Error: {error}</div>}
      <pre className="bg-slate-100 p-4 rounded overflow-auto text-sm">
        {JSON.stringify(data, null, 2)}
      </pre>
    </div>
  );
}
