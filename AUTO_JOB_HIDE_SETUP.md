# Delete or restore auto-collected jobs

Automatically collected postings live in `jobs.json`, which GitHub Actions regenerates daily.
Deleting a row directly from `jobs.json` is not enough: it may return on the next refresh.

**Solution:** administrator-controlled hidden list in Supabase. A hidden posting is excluded
from the public board even after future GitHub Actions refreshes. The source data remains
in `jobs.json`; this is a persistent *hide*, not a destructive deletion from the employer feed.

## Required one-time setup

1. Supabase `ems-careers` → SQL Editor → New query.
2. Run the entire contents of [`supabase/sql/hidden_auto_jobs.sql`](supabase/sql/hidden_auto_jobs.sql).
   This creates `public.hidden_auto_jobs`, enables RLS, denies anon writes, and grants
   necessary service-role permissions.
3. Confirm `EMS_ADMIN_DELETE_TOKEN` already exists in Supabase Edge Functions → Secrets.
   If not, create a long random token (at least 32 characters) and save it with that exact name.
   **Do not share this token in chat or commit it to GitHub.**
4. Supabase Edge Functions → `submit-job` → Code. Replace with latest
   [`supabase/functions/submit-job/index.ts`](supabase/functions/submit-job/index.ts)
   and click **Deploy updates**. The function's legacy JWT toggle should remain OFF
   for public submissions.
5. Open `https://haemin-hwang15.github.io/mes-mba-job-board/manage.html`.
   Choose **Automatic jobs**, enter your private administrator token, and select **Hide**.
   The posting disappears from public search after refresh.
6. To undo, choose **Hidden automatic jobs** and click **Restore**.

The same page can permanently delete **Manual jobs** as before, using the same token.

## Safety and limitations

- Only users with the admin token can hide or restore jobs.
- The board's public read-only list of hidden job identifiers is exposed to clients
  solely to filter displayed results. It contains job IDs, public apply URLs, company
  names and titles, not credentials.
- An automatic job hidden through this system is excluded from public display,
  not removed from the external employer website or the `jobs.json` source file.
- It remains hidden if its exact job ID **or apply URL** matches the excluded record.
- Restoring returns the listing only if the source still supplies it, its deadline
  has not passed, and the next collection has not dropped it for staleness.
- A URL change and a changed ATS job ID can cause an excluded opening to reappear;
  then hide the newly identified posting.
- The admin token is sent only to the Supabase Edge Function over HTTPS and
  is never saved in browser storage. Do not use shared/public computers for admin work.
- API deployment, SQL setup and web deployment are separate steps. Do not assume
  hides work until these are completed and tested.
