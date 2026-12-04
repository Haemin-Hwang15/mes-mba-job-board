// Configure ONLY after deploying Cloudflare Worker and creating Turnstile widget.
// Never put Turnstile secret key here. Public sitekey is safe to expose.
window.EMS_MANUAL_CONFIG = {
  apiBase: "", // Example: "https://ems-manual-jobs.YOUR_ACCOUNT.workers.dev"
  // The public Turnstile sitekey is returned by /config from the Worker.
};
