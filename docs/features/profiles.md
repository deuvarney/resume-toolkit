# Profiles page

A **profile** is a named way of running the watcher: which sources, checks and scorers, with any settings of its
own. It can `extend` another and change only what differs.

The page shows the settings in sections: **Skills**, **Unwanted**, **Scoring**, **Role focus**, **Sources**,
**Tracking** and **Advanced**. Choose whether a change applies to every profile or one, then **Review & save** to
see it before anything is written. Disconnected, it gives you the lines to paste instead.

- **Test** boxes show whether a pattern matches a phrase.
- **Browse terms…** suggests skills and titles.
- **＋ New profile** starts one from a template.
- **Copy command** gives the `jobwatch` command for the profile shown.

`uv run jobwatch --profiles` lists them, and `uv run toolkit check` validates the file.

## Limits

A profile can't be deleted from the page (#209), and there is no role focus editor (#107).

---
[How to test it](../testing/profiles.md) · [All features](../using-the-pages.md)
