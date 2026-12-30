"""Made-up jobs for the results page stories (no real companies or postings)."""

import json

DAY = "2026-01-05"
TEXT = (
    "We build in React and TypeScript on PostgreSQL. Ruby on Rails experience is required, "
    "and Kotlin is a plus. This role is remote or hybrid."
)


def job(**over):
    base = {
        "id": "acme-1", "title": "Senior Frontend Engineer", "company": "Acme Corp",
        "url": "https://example.com/jobs/acme-1", "location": "United States", "workplace": "Remote",
        "level": "Senior", "salary": "$160K-$190K", "salary_low": 160000, "salary_high": 190000,
        "posted": "1 Hours Ago", "source": "boards", "industries": [], "hq": "", "employees": None,
        "status": "match", "is_new": True, "age_minutes": 60, "skills": ["React", "TypeScript", "PostgreSQL", "Kotlin"],
        "lacking_skills": ["Kotlin"], "my_skills": ["React", "TypeScript", "PostgreSQL"], "flags": [],
        "has_required_section": True, "warnings": [], "less_preferred": [], "posting": None, "applied": None,
        "repost_of": None, "lacking_stacks": [], "labor_cert": None, "skills_from": "description",
        "signals": {"ratings": [], "layoffs": None}, "research": [], "score": 82, "description": TEXT,
        "score_why": ["+30 your stack in the posting: React, TypeScript", "+24 salary", "+15 level"],
    }
    return {**base, **over}


def files():
    jobs = [
        job(),
        job(
            id="globex-1", title="Staff Platform Engineer", company="Globex", salary="", salary_low=0, salary_high=0,
            score=54, has_required_section=False, less_preferred=["Ruby required: \u201cRuby on Rails experience\u201d"],
            warnings=[{"stacks": ["Go"], "reason": "named alongside a language you have", "line": "Go or Python"}],
        ),
        job(id="initech-1", company="Initech", status="rejected", blockers=["Kotlin"], blocker_line="Kotlin required"),
    ]
    day = {"day": DAY, "jobs": jobs, "errors": [], "live": None, "runs": [
        {"at": "09:00", "days": 1, "pages": 1, "listed": 3, "seconds": 5, "new": 3, "seen_before": 0, "status": "done"}]}
    settings = {"plugins": {"stack": {"base": {"dealbreakers": {"Kotlin": "Kotlin"}}}}}
    head = "window.JOBWATCH = window.JOBWATCH || {};\n"
    return {
        "index.js": head + f"JOBWATCH.days = {json.dumps([DAY])};\n",
        f"{DAY}.js": head + f"JOBWATCH[{json.dumps(DAY)}] = {json.dumps(day)};\n",
        "settings.js": head + f"JOBWATCH.settings = {json.dumps(settings)};\n",
    }
