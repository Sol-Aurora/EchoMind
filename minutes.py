"""Local document exports. Never include audio or interpret user text as markup."""

from io import BytesIO
from pathlib import Path
import re
from xml.sax.saxutils import escape

from flask import abort, send_file


def stamp(row):
    seconds = int(row["start"])
    return f"[{seconds // 60}:{seconds % 60:02d}]"


def sections(meeting, zh):
    rows = meeting["rows"]
    for kind, en, cn in [
        ("Decision", "Decisions", "会议决策"),
        ("Task", "Action items", "待办事项"),
        ("Question", "Open questions", "待确认问题"),
        ("Note", "Notes", "会议笔记"),
    ]:
        lines = []
        for n in meeting["notes"]:
            if n["kind"] != kind:
                continue
            prefix = stamp(rows[n["source"]])
            if kind == "Task":
                owner = n.get("owner") or ("未分配" if zh else "Unassigned")
                due = n.get("due") or ("无截止日期" if zh else "No deadline")
                prefix = ("[x] " if n.get("done") else "[ ] ") + prefix + f" {owner} · {due} —"
            if n.get("stale"):
                prefix += " [原文已修改，请核对]" if zh else " [Source edited, review]"
            lines.append(f"{prefix} {n['text']}")
        if lines:
            yield cn if zh else en, lines
    transcript = []
    for row in rows:
        speaker = row.get("speaker", "")
        if row.get("suggested"):
            speaker += " (待核对)" if zh else " (unconfirmed)"
        transcript.append(stamp(row) + " " + (speaker + " — " if speaker else "") + row["text"])
    yield "转写全文" if zh else "Transcript", transcript


def clean(text):
    return re.sub(r"[\x00-\x1f\x7f]", " ", text)


def markdown(title, blocks):
    def literal(text):
        return re.sub(r"([\\`*_{}\[\]()<>#!|~&])", r"\\\1", text)

    lines = ["# " + literal(title)]
    for heading, items in blocks:
        lines.extend(["", "## " + heading, ""])
        for line in items:
            box = line[:4] if line.startswith(("[ ] ", "[x] ")) else ""
            lines.append("- " + box + literal(line[len(box):]))
    return ("\n".join(lines) + "\n").encode()


def word(title, blocks):
    from docx import Document
    from docx.shared import Pt, RGBColor
    from docx.oxml.ns import qn

    doc = Document()
    doc.core_properties.title = title
    doc.core_properties.author = "EchoMind"
    for name in ("Normal", "Title", "Heading 1"):
        style = doc.styles[name]
        style.font.name = "Calibri"
        style.element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
        style.font.size = Pt({"Normal":11, "Title":23, "Heading 1":15}[name])
        style.font.color.rgb = RGBColor.from_string("5942BF" if name == "Heading 1" else "20233A")
    doc.add_heading(title, 0)
    for heading, lines in blocks:
        doc.add_heading(heading, 1)
        for line in lines:
            doc.add_paragraph(line)
    buffer = BytesIO()
    doc.save(buffer)
    return buffer.getvalue()


def pdf(title, blocks):
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.cidfonts import UnicodeCIDFont
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import Paragraph, SimpleDocTemplate
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.colors import HexColor

    font = "STSong-Light"
    path = Path("C:/Windows/Fonts/Deng.ttf")
    if path.is_file():
        font = "EchoDeng"
        pdfmetrics.registerFont(TTFont(font, str(path)))
    else:
        pdfmetrics.registerFont(UnicodeCIDFont(font))
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, title=title, author="EchoMind",
                            leftMargin=50, rightMargin=50, topMargin=60, bottomMargin=55)
    content = []

    def add(text, size, heading=False):
        style = ParagraphStyle("line", fontName=font, fontSize=size, leading=size*1.55,
                               wordWrap="CJK", spaceAfter=8, spaceBefore=8 if heading else 0,
                               keepWithNext=heading, textColor=HexColor("#5942BF" if heading else "#20233A"))
        content.append(Paragraph(escape(text), style))

    def footer(canvas, document):
        canvas.setFont("Helvetica", 9)
        canvas.setFillColor(HexColor("#676D80"))
        canvas.drawString(54, 30, "EchoMind")
        canvas.drawRightString(A4[0]-54, 30, str(document.page))

    add(title, 21)
    for heading, lines in blocks:
        add(heading, 14, True)
        for line in lines:
            add(line, 11)
    doc.build(content, onFirstPage=footer, onLaterPages=footer)
    return buffer.getvalue()


def export(meeting, fmt, zh):
    formats = {
        "md": (markdown, "text/markdown"),
        "docx": (word, "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
        "pdf": (pdf, "application/pdf"),
    }
    if fmt not in formats:
        abort(404)
    render, mime = formats[fmt]
    blocks = [(h, [clean(line) for line in lines]) for h, lines in sections(meeting, zh)]
    data = render(clean(meeting["title"]), blocks)
    return send_file(BytesIO(data), mimetype=mime, as_attachment=True,
                     download_name=f"meeting-{meeting['id']}.{fmt}")
