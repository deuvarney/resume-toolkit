# Acme Analytics work log (Mar 2022 – present)

SAMPLE for a fictional user. What you did at your current job, project by
project, in your own words. It's the richest source for resume bullets and
application answers, so include numbers you can stand behind and leave out
anything you can't. Name the log after your employer if you like
(e.g. reference/acme-analytics-work-log.md).

## Reporting app rebuild (2022–2023)
- Problem: the old reporting app took ~6 s to load and customers complained.
- What I did: led the rewrite in React + TypeScript; split the slow API into
  paged endpoints; added caching for the heaviest reports.
- Result: under 2 s for 400 retail customers; support tickets about slowness stopped.

## Event-driven imports (2023–2024)
- Problem: nightly batch imports meant data was a day old.
- What I did: designed a Lambda + SQS pipeline with retries and a dead-letter queue.
- Result: data lands within minutes; the batch servers were retired.

## Report export service (2024–present)
- Owned it end to end: design doc, build, launch, on-call.
- Failed exports went from 3% to under 0.5% after adding idempotent retries.

## Cross-cutting
- Contract tests between the front end and four services.
- Mentored three engineers; wrote the onboarding guide.
