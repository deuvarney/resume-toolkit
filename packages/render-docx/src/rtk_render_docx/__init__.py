"""Renderer: a Word (.docx) copy of a resume or cover letter, for sites that ask
for Word. Same text and order as the PDF; the layout is Word's own (one page is
likely but not checked: the PDF is the one-page reference)."""

from rtk_core.api import Renderer, Resume
from rtk_core.plugins import PluginError


class Docx(Renderer):
    settings_help = {
        "font": "The font of the Word copy of a resume. It only changes the .docx file; the PDF keeps the format's font.",
        "size": "The body text size of the Word copy, in points. It does not change the PDF.",
    }
    name = "docx"
    extension = "docx"
    description = "Word (.docx) copy via python-docx"
    defaults = {"font": "Calibri", "size": 10}

    def render(self, doc, html_path, out_path):
        try:
            import docx
            from docx.shared import Pt, RGBColor
        except ImportError as e:
            raise PluginError(f"the docx renderer needs python-docx ({e})") from None
        d = docx.Document()
        style = d.styles["Normal"]
        style.font.name, style.font.size = self.settings["font"], Pt(self.settings["size"])
        for s in d.sections:
            s.top_margin = s.bottom_margin = s.left_margin = s.right_margin = Pt(36)
        blue = RGBColor(0x1F, 0x4E, 0x9A)

        def para(text="", bold=False, italic=False, size=None, color=None, space=2, align=None):
            p = d.add_paragraph()
            p.paragraph_format.space_after = Pt(space)
            if align:
                p.alignment = align
            if text:
                r = p.add_run(text)
                r.bold, r.italic = bold, italic
                if size:
                    r.font.size = Pt(size)
                if color:
                    r.font.color.rgb = color
            return p

        def heading(text):
            para(text.upper(), bold=True, color=blue, space=1)

        if isinstance(doc, Resume):
            para(doc.name + (f" | {doc.role}" if doc.role else ""), bold=True, size=16, color=blue)
            para(doc.contact, space=6)
            heading("Summary")
            para(" ".join(doc.summary), space=6)
            heading("Experience")
            for r in doc.roles:
                org, _, title = r.head.partition(" - ")
                p = para(org.strip(), bold=True, space=0)
                if title:
                    p.add_run(f" - {title.strip()}").italic = True
                if r.dates:
                    para(r.dates, size=self.settings["size"] - 1, space=1)
                for b in r.bullets:
                    d.add_paragraph(b, style="List Bullet").paragraph_format.space_after = Pt(0)
            heading("Skills")
            for skill_line in doc.skills:
                cat, _, items = skill_line.lstrip("➢ ").partition(":")
                p = d.add_paragraph(style="List Bullet")
                p.add_run(cat.strip()).bold = True
                p.add_run(f": {items.strip()}")
            heading("Education")
            for edu in doc.education:
                para(edu, bold=not edu.isupper())
        else:
            head, *rest = doc.blocks
            para(head[0], bold=True, size=14, color=blue, space=0)
            for line in head[1:]:
                para(line, space=0)
            para()
            for block in rest:
                if all(ln[:2] in ("* ", "● ", "➢ ", "- ", "• ") for ln in block):
                    for ln in block:
                        d.add_paragraph(ln[2:], style="List Bullet")
                else:
                    para(
                        " ".join(block) if len(block) > 1 and not block[0].endswith(",") else "\n".join(block), space=8
                    )
        d.save(out_path)
