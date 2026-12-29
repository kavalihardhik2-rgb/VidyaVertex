"""Convert simple Markdown (headings, bullets, numbered lists, bold) into a .docx file in memory."""
from __future__ import annotations

import io
import re

import docx
from docx.shared import Pt

_BOLD = re.compile(r"(\*\*[^*]+\*\*)")


def _add_runs(paragraph, text: str) -> None:
    for part in _BOLD.split(text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            paragraph.add_run(part[2:-2]).bold = True
        else:
            paragraph.add_run(part.replace("`", ""))


def markdown_to_docx(title: str, markdown: str) -> bytes:
    document = docx.Document()
    style = document.styles["Normal"]
    style.font.size = Pt(11.5)
    document.add_heading(title, level=0)
    for raw in markdown.splitlines():
        line = raw.rstrip()
        if not line.strip() or line.strip().startswith("<!--"):
            continue
        stripped = line.lstrip()
        heading = re.match(r"^(#{1,6})\s+(.*)$", stripped)
        if heading:
            document.add_heading(heading.group(2).strip("# "), level=min(len(heading.group(1)), 4))
        elif re.match(r"^[-*•]\s+", stripped):
            p = document.add_paragraph(style="List Bullet")
            _add_runs(p, re.sub(r"^[-*•]\s+", "", stripped))
        elif re.match(r"^\d+[.)]\s+", stripped):
            p = document.add_paragraph(style="List Number")
            _add_runs(p, re.sub(r"^\d+[.)]\s+", "", stripped))
        elif re.match(r"^-{3,}$", stripped):
            continue
        else:
            _add_runs(document.add_paragraph(), stripped)
    buf = io.BytesIO()
    document.save(buf)
    return buf.getvalue()
