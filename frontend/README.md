# JobScout frontend

Next.js 16 (App Router) + React 19 + Tailwind CSS 4.

```bash
npm install
cp .env.example .env.local   # NEXT_PUBLIC_API_URL=http://localhost:5000
npm run dev                  # http://localhost:3000
npm run lint
npm run build                # needs NEXT_PUBLIC_API_URL
```

| Page | What it does |
|---|---|
| `/` | search box, live stats, latest jobs |
| `/jobs` | search and filters (kept in the URL), save jobs, create an email alert |
| `/jobs/[id]` | full job, apply link, "I applied" tracker, similar jobs, share |
| `/saved` | saved jobs with notes |
| `/applications` | application tracker with statuses and notes |
| `/alerts` | manage job alerts; `/alerts/unsubscribe` handles email links |
| `/account` | profile, change password, delete account |
| `/forgot-password`, `/reset-password` | password reset by email |
| `/admin` | source health and counts (admins only) |

Sessions live in `localStorage`; `src/lib/api.ts` refreshes the access token once when
it expires and sends the user to log in if the refresh fails.
