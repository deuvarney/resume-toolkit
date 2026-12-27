- **Failed job pages are retried** (#3): a job page that fails to load goes on a
  retry list (`jobs/retry.json`) and is loaded first by the next run, whatever that
  run's listing window, up to 3 attempts within 7 days. Jobs a rate limit left
  unchecked are queued too, without counting an attempt. Retries go through the
  source's normal page load, so its pacing, backoff and request cap still apply (a
  retry counts toward them), and only sources in the run's profile are retried.
  Errors say "queued for retry, attempt 1 of 3" or "gave up after 3 attempts"; the
  run summary and the page's run details count retries (loaded, still failing,
  gave up, queued). Dry runs don't touch the list.
