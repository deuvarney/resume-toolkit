"""Built-in renderers: the HTML page and the Markdown copy of a resume."""

from rtk_core.api import Renderer, Resume


class Html(Renderer):
    name = "html"
    extension = "html"
    description = "The HTML page (open in Chrome: editable, with a live fits/over badge)"

    def render(self, doc, html_path, out_path):
        if out_path != html_path:
            out_path.write_text(html_path.read_text())


class Markdown(Renderer):
    name = "markdown"
    extension = "md"
    description = "Markdown copy of a resume (headings for sections and roles, - bullets)"

    def render(self, doc, html_path, out_path):
        if not isinstance(doc, Resume):
            return "skipped (resumes only)"
        L = [f"# {doc.name}" + (f" | {doc.role}" if doc.role else ""), "", doc.contact, ""]
        L += ["## SUMMARY", "", " ".join(doc.summary), "", "## EXPERIENCE", ""]
        for r in doc.roles:
            L.append(f"### {r.head}")
            if r.dates:
                L.append(f"**{r.dates}**")
            L.append("")
            L += [f"- {b}" for b in r.bullets] + [""]
        L += ["## SKILLS", ""] + [f"- {s.lstrip('➢ ').strip()}" for s in doc.skills] + [""]
        L += ["## EDUCATION", ""]
        for e in doc.education:
            L.append(f"**{e}**" if e.isupper() else f"### {e}")
        out_path.write_text("\n".join(L).rstrip() + "\n")
