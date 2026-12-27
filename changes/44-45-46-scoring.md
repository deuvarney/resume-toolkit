- **`skills`: `common_skills`, `common_points_each`** (#44): skills nearly every
  posting names (Git, CI/CD, APIs) still show on the card ("also: Git, Docker") but
  are worth `common_points_each` (default 0) instead of `skill_points_each`. Empty
  list (the default) = scores as before.
- **`skills`: `few_tools_threshold`, `few_tools_points`, `known_tools`** (#45): a
  posting read as text that names fewer than the threshold technologies of any kind
  (yours or not, common skills not counted), none you lack or avoid (dealbreakers,
  less preferred), gets at least `few_tools_points` for stack ("+24 stack barely
  named (neutral)"). Off by default (0); jobs with source skill tags never get it.
- **`industry`: `from_description`** (#46): a job with no industry tags is matched on
  the company's own intro (before the first role heading, else the first
  `intro_lines` lines), skipping benefits, pay and legal lines; "healthy" never
  counts, and "security" / "payments" / "insurance" count only next to a company cue
  ("security company", "insurance carriers"). Off by default.
- **Skills no longer match inside domains or email addresses**: "AI" in
  "name@company.ai" or a ".io" domain doesn't count as a skill any more, so a few cards
  lose points they never earned.
