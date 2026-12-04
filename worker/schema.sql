CREATE TABLE IF NOT EXISTS manual_jobs (
  id TEXT PRIMARY KEY,
  company TEXT NOT NULL,
  title TEXT NOT NULL,
  location TEXT NOT NULL DEFAULT '',
  category TEXT NOT NULL DEFAULT '',
  job_type TEXT NOT NULL,
  industry TEXT NOT NULL,
  posted_date TEXT,
  deadline TEXT,
  apply_url TEXT NOT NULL UNIQUE,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_manual_jobs_created_at ON manual_jobs(created_at DESC);
