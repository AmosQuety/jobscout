export default function JobCardSkeleton() {
  return (
    <div className="bg-white rounded-xl border border-slate-200 p-5 w-full animate-pulse flex flex-col min-h-[160px]">
      <div className="flex justify-between items-start mb-4">
        <div className="space-y-3 w-2/3">
          <div className="h-5 bg-slate-200 rounded-md w-full"></div>
          <div className="h-4 bg-slate-100 rounded-md w-3/4"></div>
        </div>
        <div className="h-8 w-20 bg-slate-100 rounded-md"></div>
      </div>
      
      <div className="mt-auto flex flex-wrap gap-2 pt-4">
        <div className="h-6 w-24 bg-slate-100 rounded-full"></div>
        <div className="h-6 w-20 bg-slate-100 rounded-full"></div>
        <div className="h-6 w-16 bg-slate-100 rounded-full"></div>
      </div>
    </div>
  );
}
