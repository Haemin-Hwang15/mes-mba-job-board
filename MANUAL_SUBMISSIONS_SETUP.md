# EMS Careers: deploy public manual job submissions

The GitHub Pages frontend is static. The **Submit a job** button needs a separate
Cloudflare Worker and D1 database. The source code is in `worker/`.
No GitHub token or administrator approval is used for individual submissions.

## Configure

1. Create a Cloudflare account and sign in. Install Node.js locally.
2. From the repository's `worker` directory, run `npx wrangler login`.
3. Create D1: `npx wrangler d1 create ems-manual-jobs`.
   Copy the resulting database ID into `worker/wrangler.toml` as `database_id`.
4. Create a **Cloudflare Turnstile** widget for the hostname
   `haemin-hwang15.github.io` in your Cloudflare dashboard. Add the public
   sitekey to `TURNSTILE_SITE_KEY` in `worker/wrangler.toml`.
5. Apply the database schema (from `worker/`):
   `npx wrangler d1 execute ems-manual-jobs --remote --file=./schema.sql`
6. Set the **private** Turnstile secret in Cloudflare:
   `npx wrangler secret put TURNSTILE_SECRET`
   Never commit this secret to Git.
7. Deploy the Worker: `npx wrangler deploy`. Copy the
   `https://...workers.dev` URL from the output.
8. Edit `manual-api-config.js` in the GitHub repository, setting `apiBase`
   to that Worker URL. Commit the change on the `main` branch.
9. Visit `submit.html`, submit a sample job URL, review/edit the fields,
   complete Turnstile and confirm. Confirm it appears in `index.html` with
   the **Manual** label.

## What this does

- The Worker attempts to parse `schema.org/JobPosting` JSON-LD and social
  metadata from the submitted HTTPS URL.
- Sites that block scraping (often LinkedIn) fall back to **manual field entry**.
- Every submitter confirms the details before the job becomes public.
- D1 stores a single posting per exact normalized URL.
- The main board combines automatic `jobs.json` postings and community
  submissions from the Worker, with a small **Manual** sticker.
- Auto-collected jobs remain managed by GitHub Actions; manually added jobs
  persist in D1 separately and are not overwritten.
- There is no moderator approval. Turnstile is required for anonymous posts.

## Important operational limits

- This is **not live until the Worker, D1, Turnstile, and apiBase are configured**.
- Publicly submitted postings are not independently fact-checked.
- Turnstile + duplicate URLs reduce abuse but do not eliminate malicious posts.
  Consider adding rate limits, report/removal tools, and auditing if traffic grows.
- Manual listings are capped at the latest 500 records in this starter version.
- The current Worker has CORS restricted to
  `https://haemin-hwang15.github.io`. If moving the site to another hostname,
  update that origin and the Turnstile allowed hostname, then redeploy.
- Do not expose the Turnstile secret, GitHub personal-access token, or D1 credentials.
- Cost is subject to Cloudflare's current free usage limits and pricing.

Cloudflare guides:
- https://developers.cloudflare.com/d1/get-started/
- https://developers.cloudflare.com/turnstile/get-started/
- https://developers.cloudflare.com/turnstile/get-started/server-side-validation/
