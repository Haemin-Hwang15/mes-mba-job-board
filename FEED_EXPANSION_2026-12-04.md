# EMS Careers — Public job-feed expansion (December 4, 2026)

## Status

- **200 employers** remain in the curated Company List.
- **79 existing feed configurations preserved** without modifying their names or endpoints.
- **12 newly identified public ATS feeds** configured directly below.
- **11 additional official careers websites** configured for link-based ATS discovery (no guarantee of success).
- **102 total collection configurations** now present in `sources.json`. A *configured* source is **not** the same as a successful connection. The job collector updates `jobs.json` with actual successful and failed sources when GitHub Actions runs.
- No non-EMS employer was added to the Company List.

## Public ATS boards found

| Employer | ATS | Board | Evidence |
|---|---|---|---|
| Fever | Greenhouse | `feverup` | https://job-boards.greenhouse.io/feverup |
| DoubleVerify | Greenhouse | `doubleverify` | https://job-boards.greenhouse.io/doubleverify |
| The New York Times | Greenhouse | `thenewyorktimes` | https://job-boards.greenhouse.io/thenewyorktimes |
| AppLovin | Greenhouse | `applovin` | https://job-boards.greenhouse.io/applovin |
| Cameo | Greenhouse | `cameo` | https://job-boards.greenhouse.io/cameo |
| Semafor | Greenhouse | `Semafor` | https://job-boards.greenhouse.io/Semafor |
| Splice | Greenhouse | `splice` | https://job-boards.greenhouse.io/splice |
| Substack | Ashby | `substack` | https://jobs.ashbyhq.com/substack |
| Patreon | Ashby | `patreon` | https://jobs.ashbyhq.com/patreon |
| Synthesia | Ashby | `synthesia` | https://jobs.ashbyhq.com/synthesia |
| Ubisoft | SmartRecruiters | `Ubisoft2` | https://jobs.smartrecruiters.com/Ubisoft2 |
| Nielsen | SmartRecruiters | `TheNielsenCompany` | https://jobs.smartrecruiters.com/TheNielsenCompany |

These public job-board paths were independently located, but **live API responses and final job counts need to be checked in GitHub Actions**.

## Official-careers-only discovery

These 11 employers already had plausible official careers URLs in `company_catalog.json`: Sony Group, Apple, Amazon (Prime Video / MGM / Amazon Games), Microsoft Gaming / Xbox / ABK, Nintendo of America, YouTube (Google), TikTok / ByteDance, Fox Corporation, Mattel, Hasbro, and The LEGO Group.

The collector fetches each known official careers page and looks for **direct ATS links** to Greenhouse, Lever, Ashby, or SmartRecruiters. It only tries an ATS if the employer's own careers page contains an associated link. Websites with inaccessible pages, client-side-only listings, or different ATS systems will remain **Not connected**, not fabricated.

## Collector improvements

- Adds free, public SmartRecruiters posting API collection with pagination capped at 500 jobs per company.
- Captures 2027 internships even when titles lack the existing business-function keywords; excluded engineering roles remain excluded.
- Adds relevant operations, strategic planning, and project-manager title filters.
- Preserves existing stale-removal behavior and manual listings. Does not alter Supabase or administrator access.
- Scheduled daily job board update remains `09:17 UTC` (including automatic refresh after `sources.json` / `collect_jobs.py` changes).

## Remaining gaps

A substantial share of the other employers use Workday, customized ATS sites or websites that require JavaScript or login. Their postings cannot be safely or comprehensively collected by the present free, standard-library-only implementation. Keep reporting `sources_failed` and `sources_connected` separately. **Do not call a source connected merely because its URL has been configured.**
