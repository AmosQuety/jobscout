export default async function ServerTestPage() {
  let data = null;
  let error = null;
  try {
    const res = await fetch('http://localhost:5000/api/v1/jobs', { cache: 'no-store' });
    if (!res.ok) throw new Error(`HTTP error! status: ${res.status}`);
    data = await res.json();
  } catch (err: any) {
    error = err.message;
  }

  return (
    <div className="p-10">
      <h1 className="text-2xl font-bold mb-4">Server Fetch Test</h1>
      {error && <div className="text-red-500 mb-4">Error: {error}</div>}
      <pre className="bg-slate-100 p-4 rounded overflow-auto text-sm">
        {JSON.stringify(data, null, 2)}
      </pre>
    </div>
  );
}
