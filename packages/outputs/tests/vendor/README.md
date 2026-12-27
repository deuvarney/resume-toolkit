# Test-only vendored files

- `axe.min.js`: [axe-core](https://github.com/dequelabs/axe-core) 4.14.1, the
  accessibility engine the results-page tests run in headless Chrome
  (`run_page(..., axe=True)` in `../conftest.py`). Licensed under MPL-2.0
  (`LICENSE`; bundled third-party notices in `LICENSE-3RD-PARTY.txt`); the file is
  unmodified, copyright header kept.

Nothing here is copied into the pages the viewer output writes for a user
(`viewer.py` only writes files from `src/rtk_outputs/`); the tests load it into a
sandbox copy of the page.
