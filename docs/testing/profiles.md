# Profiles page

Changing skills, unwanted stacks, scoring, sources and tracking without editing the file.

**Code:** `packages/outputs/src/rtk_outputs/preferences.html`, `controls.js`, `toml.js`

## Automated

```
uv run pytest packages/outputs/tests/test_settings_data.py packages/outputs/tests/test_editor_controls.py packages/outputs/tests/test_forms_index.py
```

## Manual

### Settings (disk, server, demo)

| # | Do this | Expected result | Automated by |
|---|---|---|---|
| 1 | Open **Profiles** and visit Skills, Unwanted, Scoring, Role focus, Sources, Tracking and Advanced | Each shows its settings with current values | `viewer_prefs::sections_one_at_a_time_search_and_changed_only` |
| 2 | Add a skill under **Skills you have** | A bar with **Review & save** appears | partly: `viewer_prefs::save_writes_only_the_changes_with_backup_changelog_and_undo` |
| 3 | Click **Review & save** | The change is shown before anything is written | `viewer_prefs::review_dialog_lists_changes_and_saves_the_edited_changelog_line` |
| 4 | **Save to toolkit.toml**, then undo (not connected: copy the lines) | The file matches what you reviewed, then what it was before | `viewer_prefs::save_writes_only_the_changes_with_backup_changelog_and_undo`, `viewer_prefs::not_connected_the_snippet_is_copied` |
| 5 | **Unwanted** → type a phrase in a pattern's **Test** box | It says whether the pattern matches | `viewer_prefs::regex_tester_translates_highlights_and_uses_the_pattern` |
| 6 | **Browse terms…** on a list | Suggested terms can be added | `viewer_prefs::browse_terms_search_letters_and_adding` |
| 7 | **＋ New profile** | A profile is added from a starting point and appears in the Profile list | `viewer_prefs::a_new_profile_from_the_frontend_template_is_saved_as_its_own_tables` |
| 8 | Choose `profile "default" only`, change one setting and save | It is written under that profile only | partly: `viewer_prefs::resetting_a_profile_override_removes_its_line` |
| 9 | **Copy command** | A `jobwatch` command for this profile and window | `viewer_prefs::the_run_command` |

![The Profiles page](profiles.png)

## Not covered by the automated tests

- Deleting a profile isn't offered yet (#209); neither is a `role_focus` editor (#107).

[What it does](../features/profiles.md) · [All testing guides](../new-version-testing.md)
