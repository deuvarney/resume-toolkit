"""Job check: can you be hired from one of your home states?

    [plugins.eligibility]
    profile = "reference/applicant-profile.toml"   # home states, commute area (private)
    reject_excluded = true                          # false: excluded jobs only warn

Without the profile file the check is skipped (logged), never guessed.
"""

from rtk_core.api import Check

from .rules import check as check_lines
from .rules import classify, load_profile, posting_file, states_in

__all__ = ["Eligibility", "check_lines", "classify", "load_profile", "posting_file", "states_in"]


class Eligibility(Check):
    settings_help = {
        "profile": "Path to your applicant profile (home states, work authorization, commute area). The check reads it on every run to judge where a posting says you must live or work.",
        "reject_excluded": "On: a job whose text rules out where you live is rejected. Off: it stays in the list with a warning, so you can judge it yourself.",
        "enabled": "Turns the location eligibility check on or off without removing it from your profiles.",
    }
    name = "eligibility"
    description = "Rejects jobs that can't hire in any of your home states; warns on partial lists and office rules"
    defaults = {"profile": "reference/applicant-profile.toml", "reject_excluded": True, "enabled": True}

    def setup(self):
        self.profile = None
        if not self.settings.get("enabled", True):
            return
        path = self.ctx.paths.resolve(self.settings["profile"]) if self.ctx else None
        if path is not None and path.exists():
            self.profile = load_profile(path)
        elif self.ctx:
            self.ctx.log.info(f"eligibility: no profile at {path}; location check skipped")

    def check(self, job, lines):
        if not self.profile:
            return
        r = check_lines(lines, self.profile, job.get("workplace", ""), job.get("location", ""), job.get("title", ""))
        job["eligibility"] = {k: r[k] for k in ("verdict", "reason", "ok_states", "evidence")}
        line = r["evidence"][0] if r["evidence"] else r["reason"]
        if r["verdict"] == "excluded" and self.settings.get("reject_excluded", True):
            job["check"]["blockers"].append((["Location"], line))
        elif r["verdict"] in ("limited", "warn"):
            job["check"]["soft"].append((["Location"], line, r["reason"]))
