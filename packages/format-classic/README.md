# rtk-format-classic

Document formats: the classic one-page resume and its matching cover letter.
The layout is Google Docs style: a blue top rule, name | title, blue small-caps
section heads, ➢ bullets; the letter has a bold blue name, a Hiring Manager block
and ● bullets.

The pages are `resume.html` and `letter.html` in this package; change the look
there, never per document. The resume format owns the budgets the resume checker
enforces (bullets per role, characters per bullet and line, the whole page);
override them in `[plugins.classic]`.

<!-- generated: uv run toolkit readmes (edit above this line, not below) -->

## Reference

- **Distribution:** `rtk-format-classic` 0.0.1 · import `rtk_format_classic` · Python >=3.11
- **Depends on:** `rtk-core`, `rtk-documents`
- **Tests:** `uv run pytest packages/format-classic`

### Plugins

| Plugin | What it does |
|---|---|
| `format.classic` | One-page resume, Google Docs style (budgets: 5/4/2 bullets, 6 skills lines) |
| `format.classic_letter` | One-page cover letter to match the classic resume |

#### `format.classic`

Settings, with their defaults, in `user/toolkit.toml`:

```toml
[plugins.classic]
bullets_per_role = [5, 4, 2]
bullet_chars = [220, 200, 170]
one_line_chars = 115
three_line_chars = 330
summary_chars = 550
skills_lines = 6
skill_line_chars = 113
total_chars = 3650
```

#### `format.classic_letter`

Settings, with their defaults, in `user/toolkit.toml`:

```toml
[plugins.classic_letter]
min_words = 280
max_words = 340
```

<!-- end generated -->
