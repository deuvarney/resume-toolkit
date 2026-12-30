# Storybook

The toolkit's controls, shared styles, page layouts and results page states on their own. The stories import the files the pages ship
with, so a change there shows here.

```
cd storybook
npm install
npm run storybook   # http://localhost:6006
npm run build       # static copy in storybook-static/
```

`data.py` writes `generated/book.json` (profiles, layouts, page templates and the sample documents) and
`generated/site` (the results page with made-up jobs from `sample_jobs.py`, for the "Results page" stories)
before either command; it needs `uv`. Node 20 or newer.

The demo site publishes it at `storybook/` and links to it from the page footer:
`scripts/build_demo.py --storybook storybook/storybook-static` (the pages workflow does this).
