# EMS Careers — Manage manually submitted jobs and stale automatic listings

## Manual submissions: administrator deletion
The job board now links to **Manage manual jobs** in its footer:
`https://haemin-hwang15.github.io/mes-mba-job-board/manage.html`

- Search manual postings by company or title, select **Delete**, and confirm.
- Deletion is permanent and restricted to the EMS Careers administrator.
- The public website does **not** contain the administrator token and never stores it.
- Do not share this token, paste it into chat, or commit it to GitHub.

### One-time activation (Supabase)

1. In a password manager, generate a long random password (at least **32 characters**, ideally 48+ characters). Avoid a human-readable short password.
2. Supabase → project `ems-careers` → **Edge Functions → Secrets** → Add:
   **Name:** `EMS_ADMIN_DELETE_TOKEN`
   **Value:** the random password you generated. **Save**.
3. Supabase → **Edge Functions → submit-job → Code**: replace the entire function with the latest
   [`supabase/functions/submit-job/index.ts`](supabase/functions/submit-job/index.ts)
   and click **Deploy updates**.
4. Confirm **Verify JWT with legacy secret** remains **OFF** (the function validates admin deletion through the secret token and public job submissions through Turnstile).
5. Open `manage.html`, enter the administrator token, load listings, and test removing an unwanted *manual* listing.
6. Reload the job board; the removed listing should be gone. If not, check the Edge Function Logs.

The existing backend service-role grants must include `SELECT` and `DELETE` on `public.manual_jobs`.
**Never** give `DELETE` permission to anonymous visitors. The function checks the secret before deleting.

If a manual posting expires, the admin can delete it here. A public report/remove workflow can be added later.

## Automatic jobs: stale cleanup policy

The automated GitHub Action continues to collect ATS jobs each day.

1. **Deadline expired** — hide a job once its explicit application deadline date is in the past.
2. **Successful source refresh** — jobs no longer returned by the employer feed disappear on that refresh.
3. **Temporary source failure** — preserve previously found jobs for up to **14 days** after their last successful fetch.
   After 14 days without a successful refresh, remove stale cached jobs.
4. **No verified deadline** — never assume a posting expired merely because of its posted date.

Last successful fetch is tracked as `last_seen` in `jobs.json`. On the first update after this change,
older jobs fall back to the previous file's `last_updated` time as their initial last-seen timestamp.
The next scheduled collection runs daily at 09:17 UTC; source file changes also trigger it.

The board hides expired automatic postings immediately, while the collector cleans
expired and stale records from `jobs.json` during updates.

**Important:** Older jobs that still appear in a working employer feed are not automatically
removed simply for being old. A false or stale posting can require explicit exclusion
or checking the employer's active application page.

## Homepage

The hero banner now has a **＋ Submit a job** action linking to `submit.html`.

## Deployment / limitations
- Merge the PR for GitHub Pages and scheduled collector changes.
- Supabase function changes require a separate **Deploy updates** in Supabase.
- Administrator deletion is **inactive** until the `EMS_ADMIN_DELETE_TOKEN` secret is configured.
- Removing from the board does not delete an opening from the employer's own website.
