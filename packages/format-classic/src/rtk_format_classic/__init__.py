"""Document format: the classic one-page resume and cover letter.

A Google Docs-style layout (blue top rule, name | title, blue small-caps section
heads, ➢ bullets; letter: bold blue name, Hiring Manager block, ● bullets). The
pages are resume.html and letter.html here; change the look there.

    [plugins.classic]        # budgets the linters check (defaults below)
    bullets_per_role = [5, 4, 2]
    bullet_chars = [220, 200, 170]
    ...
"""

import html
import re
from pathlib import Path

from rtk_core.api import Format
from rtk_documents.linters import DEFAULT_BUDGETS
from rtk_documents.parse import is_date

HERE = Path(__file__).resolve().parent


def e(s):
    return html.escape(s, quote=False)


def role_head(line):
    """'Acme Corp | Remote - Staff Software Engineer' -> bold org | place, italic title."""
    org, _, title = line.partition(" - ")
    org = " | ".join(e(x.strip()) for x in org.split("|"))
    return f'<div class="role-head"><b>{org}</b>' + (f" <i>- {e(title.strip())}</i>" if title else "") + "</div>"


def build(name, role, contact, body):
    out = [
        "<header>",
        f"<h1>{e(name)}" + (f'<span class="sep">|</span><span class="role">{e(role)}</span>' if role else "") + "</h1>",
        '<div class="contact">'
        + '<span class="sep">|</span>'.join(e(x.strip()) for x in contact.split("|"))
        + "</div>",
        "</header>",
    ]
    out += [
        '<section class="sec-summary"><h2>Summary</h2>',
        '<p class="summary">' + e(" ".join(body["SUMMARY"])) + "</p></section>",
    ]
    out.append('<section class="sec-experience"><h2>Experience</h2>')
    bullets = []
    for ln in body["EXPERIENCE"]:
        if ln.startswith("➢"):
            bullets.append(f"<li>{e(ln[1:].strip())}</li>")
            continue
        if bullets:
            out.append("<ul>" + "".join(bullets) + "</ul>")
            bullets = []
        out.append(f'<div class="dates">{e(ln)}</div>' if is_date(ln) else role_head(ln))
    if bullets:
        out.append("<ul>" + "".join(bullets) + "</ul>")
    out.append(
        '</section><div class="sec-side" style="display:contents"><section class="sec-skills"><h2>Skills</h2><ul class="skills">'
    )
    for ln in body["SKILLS"]:
        cat, _, items = ln.lstrip("➢ ").partition(":")
        out.append(f"<li><b>{e(cat.strip())}</b>: {e(items.strip())}</li>")
    out.append('</ul></section><section class="sec-education"><h2>Education</h2><div class="edu">')
    for ln in body["EDUCATION"]:
        out.append(f'<div class="dates">{e(ln)}</div>' if is_date(ln) else role_head(ln))
    out.append("</div></section></div>")
    return "\n".join(out)


def build_letter(blocks):
    """Blocks: name+contact, date, 'Hiring Manager'+company, body paragraphs (a
    block of '*'/'●'/'➢'/'-' lines becomes a list), sign-off."""
    head, date, to, *body = blocks
    out = ["<header>", f'<p class="name">{e(head[0])}</p>']
    for ln in head[1:]:
        parts = '<span class="sep"> | </span>'.join(e(x.strip()) for x in ln.split("|"))
        out.append(f'<p class="contact">{parts}</p>')
    out.append("</header>")
    out.append(f'<p class="date">{e(" ".join(date))}</p>')
    out.append('<p class="to"><b>' + e(to[0]) + "</b>" + "".join(f"<br>{e(ln)}" for ln in to[1:]) + "</p>")
    bullet = re.compile(r"^[*●➢•-]\s+")
    for b in body:
        if b[0].lower().startswith(("sincerely", "best", "regards", "thank you,")) and len(b) <= 2:
            out.append(f'<p class="signoff">{e(b[0])}</p>')
            if len(b) > 1:
                out.append(f'<p class="signname">{e(b[1])}</p>')
        elif all(bullet.match(ln) for ln in b):
            out.append("<ul>" + "".join(f"<li>{e(bullet.sub('', ln))}</li>" for ln in b) + "</ul>")
        else:
            out.append(f"<p>{e(' '.join(b))}</p>")
    return head[0], "\n".join(out)


class ClassicResume(Format):
    settings_help = {
        "bullets_per_role": "How many bullets each position has, newest first. The resume checker reports an error when a resume differs. Example: [5, 4, 2].",
        "bullet_chars": "The longest a bullet may be for each position, newest first, counting the bullet mark. About 115 characters make one printed line.",
        "one_line_chars": "How many characters fit on one printed line. Used to judge one-line bullets and to spot a last line of only a few words.",
        "three_line_chars": "The limit for the one bullet per position allowed to run to three lines, which needs another bullet in that position to fit on one.",
        "summary_chars": "The most characters the summary may have. The checker reports an error above it.",
        "skills_lines": "How many lines the skills section must have. The checker reports an error when the count differs.",
        "skill_line_chars": "The longest a skills line may be, so that each stays on one printed line.",
        "total_chars": "The most text the whole resume may hold and still fit on one page. The checker reports an error above it.",
    }
    name = "classic"
    doc_type = "resume"
    description = "One-page resume, Google Docs style (budgets: 5/4/2 bullets, 6 skills lines)"
    defaults = dict(DEFAULT_BUDGETS)

    def build_html(self, doc):
        page = (HERE / "resume.html").read_text()
        return page.replace("{{TITLE}}", e(f"{doc.name} — Resume")).replace(
            "{{CONTENT}}", build(doc.name, doc.role, doc.contact, doc.sections)
        )


class ClassicLetter(Format):
    settings_help = {
        "min_words": "The shortest a cover letter should be, in words. An agent writing one aims for this range.",
        "max_words": "The longest a cover letter should be, in words, so it stays on one page.",
    }
    name = "classic_letter"
    doc_type = "letter"
    description = "One-page cover letter to match the classic resume"
    defaults = {"min_words": 280, "max_words": 340}

    def build_html(self, doc):
        name, content = build_letter(doc.blocks)
        page = (HERE / "letter.html").read_text()
        return page.replace("{{TITLE}}", e(f"{name} — Cover Letter")).replace("{{CONTENT}}", content)
