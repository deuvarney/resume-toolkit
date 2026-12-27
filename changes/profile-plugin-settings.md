- **Profiles can change plugin settings**: `[profiles.<name>.plugins.<plugin>]` overrides
  `[plugins.<plugin>]` for runs with that profile (merged down `extends`), e.g. a
  `strict-stack` profile where common skills earn no stack points. `toolkit check` warns
  about unknown keys there too. Sample: `[profiles.strict-stack]` in `examples/user/toolkit.toml`.
