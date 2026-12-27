"""<home>/jobs/<day>.md: the day's results as plain text (dry runs: dry-run.md)."""

from rtk_core.api import Output
from rtk_core.util import salary_top, short


class Report(Output):
    name = "report"
    description = "Markdown report of the day's matches, rejections and errors"

    def finish(self, label, day, state, views):
        path = self.ctx.paths.jobs / ("dry-run.md" if label == "dry-run" else f"{day}.md")
        by_id = {v["id"]: v for v in views}
        runs = state["runs"]
        last = runs[-1]
        multi = len(runs) > 1
        matches = sorted(state["matches"].values(), key=lambda j: -salary_top(j["salary"]))
        rejected = list(state["rejected"].values())
        non_us = sorted(state["non_us"].values(), key=lambda j: -salary_top(j["salary"]))

        def new(j):
            return " 🆕" if multi and j.get("run") == last["n"] else ""

        L = [
            f"# Job matches — {day}",
            "",
            f"**{len(matches)} US matches**, {len(rejected)} rejected on required stack, "
            f"{len(non_us)} outside the US (listed last, not stack-checked).",
            "",
        ]
        L.append(
            "Runs today: "
            + "; ".join(
                f"{r['at']} ({r['new']} new, {r['listed']} listed, {r['seen_before']} shown on earlier days)"
                for r in runs
            )
        )
        if multi:
            L.append("🆕 marks jobs first found in the latest run.")
        L += ["Matches are sorted by top of salary range; unlisted salaries come last.", ""]
        main = [j for j in matches if not j.get("less_preferred")]
        less = [j for j in matches if j.get("less_preferred")]
        for heading, group, empty in (
            ("## Matches", main, "_None today._"),
            ("## Less preferred (see the ☕ reason on each)", less, "_None._"),
        ):
            L += [heading, ""]
            if not group:
                L += [empty, ""]
            for j in group:
                L += self.match_lines(j, by_id.get(j["id"], {}), new)
        L += ["## Rejected — required stack you lack", ""]
        if not rejected:
            L.append("_None._")
        for j in rejected:
            hits = sorted({h for hs, *_ in j["check"]["blockers"] for h in hs})
            line = j["check"]["blockers"][0][1]
            L.append(f"- [{j['title']}]({j['url']}) — {j['company']}{new(j)}: **{', '.join(hits)}** — “{short(line)}”")
        L += ["", "## Outside the US (title match only)", ""]
        if not non_us:
            L.append("_None._")
        for j in non_us:
            meta = " · ".join(x for x in [j["location"], j["salary"]] if x)
            L.append(f"- [{j['title']}]({j['url']}) — {j['company']}{new(j)} · {meta}")
        errors = [e for r in runs for e in r["errors"]]
        if errors:
            L += ["", "## Errors today", ""] + [f"- {e}" for e in errors] + ["", "Details: jobs/logs/errors.log"]
        path.write_text("\n".join(L) + "\n")
        return str(path)

    @staticmethod
    def match_lines(j, view, new):
        r = j["check"]
        L = [
            f"### [{j['title']}]({j['url']}) — {j['company']}{new(j)}",
            " · ".join(x for x in [j["workplace"], j["location"], j["level"], j["salary"], j["posted"]] if x),
        ]
        if j.get("posting"):
            L.append(f"- [Saved description]({j['posting']})")
        lc = view.get("labor_cert")
        if lc:
            L.append(
                f"- ⚖ {lc['level'].capitalize()} green-card labor-certification (PERM) ad: {', '.join(lc['signals'])}"
            )
        for reason in j.get("less_preferred", []):
            L.append(f"- ☕ {reason}")
        if j.get("top_skills"):
            L.append(f"- Top skills: {j['top_skills']}")
            lacking = view.get("lacking_stacks", [])
            if lacking:
                L.append(f"- ⚑ Top skills include {', '.join(lacking)}, but not in the required section")
        if r["flags"]:
            L.append(f"- ⚑ Mentions (not a dealbreaker): {', '.join(r['flags'])}")
        if not r["has_required_section"]:
            L.append("- ⚠ No clear required section; checked the whole posting")
        for hits, line, *why in r["soft"]:
            old = (
                "named alongside a language you have"
                if r["has_required_section"]
                else "mentioned, but no clear required section"
            )
            L.append(f"- ⚠ {'/'.join(hits)} {why[0] if why else old}: “{short(line)}”")
        L.append("")
        return L
