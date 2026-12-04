# EMS Careers — Supabase manual job submissions

This PR adds two submission methods:
1. Paste the full job description (best for LinkedIn).
2. Paste an employer job URL (best for Greenhouse, Lever, Ashby, etc.).

Both methods then show an editable review form. The submitter confirms details,
passes Turnstile, and publishes directly to the Supabase `manual_jobs` table.
There is **no administrator approval step**.

## Supabase setup

1. The `public.manual_jobs` table is already created in your Supabase SQL Editor.
   Its public role should have SELECT only; INSERT/UPDATE/DELETE must not be
   granted to `anon` or `authenticated`. RLS must remain enabled.
2. In Supabase **Edge Functions > submit-job > Code**, **replace the entire function**
   with [supabase/functions/submit-job/index.ts](supabase/functions/submit-job/index.ts)
   from this repository, then deploy it. Earlier deployed code does NOT include
   the new `parse-text` and `list` actions.
3. In the function Settings, set **Verify JWT with legacy secret** to **OFF**,
   because this function is intended for public submissions. The server validates
   input, Turnstile and database permissions; never expose service-role keys.
4. Create a **free Cloudflare Turnstile widget** for the hostname
   `haemin-hwang15.github.io`. Turnstile is used only for bot protection;
   you do NOT need Cloudflare Workers or D1.
5. Add two entries in Supabase **Edge Function Secrets**:
   - `TURNSTILE_SECRET_KEY`: private Turnstile secret, never share or commit.
   - `TURNSTILE_SITE_KEY`: public Turnstile sitekey.
   The Supabase-provided `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY`
   are used server-side. Do not paste their values into the website.
6. Confirm the public project URL in `manual-api-config.js` matches your
   Supabase **Project URL**, then merge the PR. This file contains only
   the publicly callable Edge Function URL.
7. Test a real publicly available job:
   - Open `submit.html`
   - Paste the original job URL and the LinkedIn job description text
   - Select **Extract & review**
   - Correct company, job title, location, industry, type and dates
   - Complete Turnstile and **Confirm & publish**
   - Confirm it appears on the job board with a small **Manual** sticker.

## Notes and limitations

- The pasted text parser is a **best-effort rule-based extractor**, not AI/LLM.
  Missing fields stay empty, and incorrect fields must be corrected before
  submission. The original source URL is required for Apply links.
- The URL fetcher is limited to common public applicant tracking system domains;
  LinkedIn URLs should use **Paste job description**.
- Anonymous public publishing can attract misleading submissions. Turnstile and
  unique URLs help, but do not replace reporting, moderation or abuse monitoring.
- The board displays up to 500 most recent manual submissions using the
  Supabase function. Automatic feed results remain in `jobs.json`.
- Submissions are stored in Supabase rather than GitHub.
- For a future move to `ems-careers.github.io`, update your Turnstile allowed
  hostnames and Edge Function CORS origins accordingly.
- Supabase Free may pause an inactive project; check current usage limits.

## Actions

The backend function accepts POST requests with `action` values:
`config`, `preview`, `parse-text`, `list`, `publish`.
Publishing fails closed unless `TURNSTILE_SECRET_KEY` is configured.
