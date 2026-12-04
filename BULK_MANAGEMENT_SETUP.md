# EMS Careers — bulk management of job postings

The existing `manage.html` page now supports:

- **Posted before (inclusive)**: select a cutoff date. Postings without a verifiable `posted_date` are excluded while a cutoff is active.
- **Sort by posting date**: newest first or oldest first. Unknown dates display last.
- **Search**: filter by company or job title.
- **Select all filtered** or select individual postings using checkboxes.
- **Delete selected** for manually submitted jobs (permanent database deletion).
- **Hide selected** for automatically collected jobs (persistent exclusion, including after automated collection refreshes).
- Hidden automatic jobs may be individually restored in the third tab.
- Every bulk action requires a private administrator token, a confirmation dialog, and typing the number of selected postings. Up to 100 postings can be modified in a single request.

The UI uses the **posting date**, not submission/collection date. It never guesses a missing posting date.

## Activation

After the GitHub Pages update, manually replace and deploy the latest
[`supabase/functions/submit-job/index.ts`](supabase/functions/submit-job/index.ts)
in Supabase → Edge Functions → `submit-job` → Code → **Deploy updates**.

Make sure `EMS_ADMIN_DELETE_TOKEN` is set in Edge Functions → Secrets.
If automatic hiding has not been activated, first run
[`supabase/sql/hidden_auto_jobs.sql`](supabase/sql/hidden_auto_jobs.sql)
in the SQL Editor.

**Do not share the admin token.** Anyone who knows the current shared token can
hide or delete jobs. To revoke access when administrators change, rotate the
token in Supabase Secrets and securely distribute the new token. Old tokens
will stop working after the updated secret takes effect.

## Recommended future security improvement

Replace the shared token with **Supabase Auth** accounts, an explicit admin
allowlist/role, and a deletion audit log (who made each change). This enables
per-person access removal without affecting other administrators. This is
**not yet implemented**.

## Limitations

- Each bulk request supports 1–100 jobs. Select smaller batches as needed.
- The public `list` endpoint currently returns up to 500 newest manual jobs;
  older manual jobs are not available to the bulk UI until pagination is added.
- Dates can be missing or incorrect in source feeds; confirm the selected jobs
  before deleting/hiding.
- A manual deletion is irreversible from the interface; automatic hiding is reversible.
- Data changes take effect on the public board on refresh, once the Supabase
  function has been redeployed.
