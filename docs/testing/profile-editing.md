# Edit your profile from a job

The pencil on the results page: saying where you stand on a skill, title or location while reading jobs.

**Code:** `packages/outputs/src/rtk_outputs/profile-edit.js`, `toml.js`, `terms.js`

## Automated

```
uv run pytest packages/outputs/tests/test_viewer_profile_edit.py packages/outputs/tests/test_preview_click.py
```

## Manual

### Pencil (disk, server, demo)

| # | Do this | Expected result | Automated by |
|---|---|---|---|
| 1 | Click the **pencil** ("Edit profile") | It is highlighted, skills are outlined, and each title has **Title words…** | partly: `viewer_profile_edit::a_skill_on_a_card_can_be_owned_refused_or_flagged` |
| 2 | Click a skill | A dialog with **Save for** (every profile, or chosen ones) and the choices | `viewer_profile_edit::a_skill_on_a_card_can_be_owned_refused_or_flagged` |
| 3 | Choose **I have this** | Server, demo, or disk with files connected: "Saved to toolkit.toml" with **Undo**. Nothing connected: the lines to paste | `viewer_profile_edit::a_skill_on_a_card_can_be_owned_refused_or_flagged` |
| 4 | Open `toolkit.toml` | The skill is in `my_skills`, your comments are intact and the changelog has a line | partly: `viewer_prefs::edits_change_only_their_lines_and_keep_comments` |
| 5 | Repeat with **Only these profiles** and one ticked | The change is under `[profiles.<name>.plugins…]`; shared settings unchanged | `viewer_profile_edit::a_change_can_go_to_one_profile_and_a_phrase_can_be_a_title_word` |
| 6 | Choose **Deal breaker**, then **Less preferred**, then **Undo** | The skill is only ever in one list; undo restores the last state | `viewer_profile_edit::a_skill_on_a_card_can_be_owned_refused_or_flagged` |
| 7 | **Title words…**: mark a word, a pair and a typed phrase, **Excluded** or **Wanted** | Each lands in `exclude_words` or `area_words` | `viewer_profile_edit::title_words_can_be_wanted_or_excluded` |
| 8 | Click a card's location and add a home state | `reference/applicant-profile.toml` has it | manual |
| 9 | Use **Change…** on a warning, a "Less preferred" note, a rejected row and an outside-the-US row | The matching setting opens | `viewer_profile_edit::warnings_rejected_rows_and_descriptions_lead_to_their_settings` |
| 10 | Open **Description** with the pencil on and off, select words, **Use selected text…** | Skills, deal breakers and places are coloured with a key; editing underlines other technologies and asks skill, title or place | partly: `viewer_profile_edit::warnings_rejected_rows_and_descriptions_lead_to_their_settings` |
| 11 | Turn the pencil off | Cards look as before | manual |

![Choosing what to say about a skill](edit-profile.png)

## Not covered by the automated tests

- Writing to your real `toolkit.toml` through Chrome's file picker: see [files](files.md).

[What it does](../features/profile-editing.md) · [All testing guides](../new-version-testing.md)
