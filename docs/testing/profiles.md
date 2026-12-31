# Profiles page

Changing skills, unwanted stacks, scoring, sources and tracking without editing the file.

**Code:** `packages/outputs/src/rtk_outputs/preferences.html`, `controls.js`, `toml.js`

## Automated

```
uv run pytest packages/outputs/tests/test_settings_data.py packages/outputs/tests/test_editor_controls.py packages/outputs/tests/test_forms_index.py
```

## Manual

### Settings (disk, server, demo)

| # | Do this | Expected result |
|---|---|---|
| 1 | Open **Profiles** and visit Skills, Unwanted, Scoring, Role focus, Sources, Tracking and Advanced | Each shows its settings with current values |
| 2 | Add a skill under **Skills you have** | A bar with **Review & save** appears |
| 3 | Click **Review & save** | The change is shown before anything is written |
| 4 | **Save to toolkit.toml**, then undo (not connected: copy the lines) | The file matches what you reviewed, then what it was before |
| 5 | **Unwanted** → type a phrase in a pattern's **Test** box | It says whether the pattern matches |
| 6 | **Browse terms…** on a list | Suggested terms can be added |
| 7 | **＋ New profile** | A profile is added from a starting point and appears in the Profile list |
| 8 | Choose `profile "default" only`, change one setting and save | It is written under that profile only |
| 9 | **Copy command** | A `jobwatch` command for this profile and window |

![The Profiles page](profiles.png)

## Not covered by the automated tests

- Deleting a profile isn't offered yet (#209); neither is a `role_focus` editor (#107).

[What it does](../features/profiles.md) · [All testing guides](../new-version-testing.md)
