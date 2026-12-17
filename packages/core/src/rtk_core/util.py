"""Small helpers several packages share."""

import datetime as dt
import html
import json
import os
import re


def write_atomic(path, text):
    """Write via a temp file + rename, so a reader (the live page) or a crash
    never sees a half-written file."""
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text)
    os.replace(tmp, path)


def load_json(path, default):
    try:
        return json.loads(path.read_text()) if path.exists() else default
    except json.JSONDecodeError:
        return default


def days_between(a, b):
    return (dt.date.fromisoformat(b) - dt.date.fromisoformat(a)).days


def text(fragment):
    """HTML fragment -> plain text on one line."""
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", fragment or "")).split())


def short(line, n=160):
    return line if len(line) <= n else line[: n - 1] + "…"


def salary_range(salary):
    """(low, high) annual dollars from e.g. '110K-160K Annually' or '$50-$70 Hourly'; (0, 0) if none."""
    nums = [
        float(n) * (1000 if k.upper() == "K" else 1)
        for n, k in re.findall(r"(\d+(?:\.\d+)?)\s*([Kk]?)", (salary or "").replace(",", ""))
    ]
    if not nums:
        return 0, 0
    mult = 2080 if re.search(r"hour", salary, re.I) else 1
    return int(min(nums) * mult), int(max(nums) * mult)


def salary_top(salary):
    """Top of the listed range as annual dollars, or 0 if not listed/parseable."""
    nums = [
        float(n) * (1000 if k.upper() == "K" else 1)
        for n, k in re.findall(r"(\d+(?:\.\d+)?)\s*([Kk]?)", (salary or "").replace(",", ""))
    ]
    if not nums:
        return 0
    top = max(nums)
    return top * 2080 if re.search(r"hour", salary, re.I) else top


def age_minutes(posted):
    """Minutes since posting from Built In-style text ("2 Hours Ago"); 99999 if unknown."""
    p = (posted or "").lower()
    m = re.search(r"(\d+)\s*(second|minute|hour|day)", p)
    if m:
        return int(m.group(1)) * {"second": 0, "minute": 1, "hour": 60, "day": 1440}[m.group(2)]
    if re.search(r"\ban hour\b", p):
        return 60
    return 1440 if "yesterday" in p else 99999


def posted_text(when, now=None):
    """A datetime/date -> "N Hours Ago"/"N Days Ago" text, so sources without
    Built In's wording still sort and score by age."""
    now = now or dt.datetime.now(dt.UTC)
    if isinstance(when, dt.date) and not isinstance(when, dt.datetime):
        when = dt.datetime(when.year, when.month, when.day, tzinfo=dt.UTC)
    if when.tzinfo is None:
        when = when.replace(tzinfo=dt.UTC)
    mins = max(0, int((now - when).total_seconds() // 60))
    if mins < 60:
        return f"{mins} Minutes Ago"
    if mins < 1440:
        return f"{mins // 60} Hours Ago"
    return f"{mins // 1440} Days Ago"


def help_formatter():
    """rich-argparse's colored help if installed, plain argparse's otherwise."""
    try:
        from rich_argparse import RawDescriptionRichHelpFormatter

        return RawDescriptionRichHelpFormatter
    except ImportError:
        import argparse

        return argparse.RawDescriptionHelpFormatter
