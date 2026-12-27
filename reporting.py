"""Printable analysis and complete machine-readable evidence for one run."""

import csv
import io
import math
import unicodedata
from html import escape

from reportlab.graphics.shapes import Circle, Drawing, Line, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


def csv_cell(value):
    """Disable spreadsheet formula evaluation without changing numeric negatives."""
    if isinstance(value, str):
        prefix = unicodedata.normalize("NFKC", value).lstrip(" \t\r\n\v\f\ufeff\x00")
        if prefix.startswith(("=", "+", "-", "@")) or value.startswith(
            ("\t", "\r", "\n")
        ):
            return "'" + value
    return value


def csv_report(result):
    out = io.StringIO(newline="")
    writer = csv.writer(out)
    rows = result["rows"]
    if rows:
        columns = rows[0].keys()
        writer.writerow(map(csv_cell, columns))
        writer.writerows([csv_cell(row[key]) for key in columns] for row in rows)
    else:
        writer.writerow(["No matching evidence"])
        writer.writerow([csv_cell(result["note"])])
    return out.getvalue().encode("utf-8-sig")


# Vera is bundled with ReportLab on all platforms.
for face, file in (("Vera", "Vera.ttf"), ("VeraBd", "VeraBd.ttf")):
    pdfmetrics.registerFont(TTFont(face, file))

INK = "#102F3B"
MUTED = "#465F6B"
TEAL = "#007769"
COPPER = "#BC4F23"
RULE = colors.HexColor("#D1DFE2")
PAPER = colors.HexColor("#F2F7F7")
MARGIN = 42
WIDTH = A4[0] - MARGIN * 2 - 12  # SimpleDocTemplate reserves 6 pt inside each edge.
PRINT = str.maketrans(
    {
        "–": "-",
        "—": "-",
        "‑": "-",
        "−": "-",
        "→": "->",
        "↑": "up",
        "↓": "down",
        "₹": "INR ",
        "₨": "Rs ",
        "Δ": "Change",
        "₂": "2",
        "₃": "3",
    }
)


def paragraph(value, size=9, color=INK, bold=False, *, align=0, url=None):
    text = escape(str(value).translate(PRINT))
    if url:
        text = f'<link href="{escape(url, quote=True)}"><u>{text}</u></link>'
    style = ParagraphStyle(
        "text",
        fontName="VeraBd" if bold else "Vera",
        fontSize=size,
        leading=size * 1.38,
        textColor=colors.HexColor(color),
        alignment=align,
        splitLongWords=True,
    )
    return Paragraph(text, style)


def number(value):
    if value is None:
        return "N/A"
    if isinstance(value, float):
        if 0 < abs(value) < 0.0001:
            return f"{value:.3g}"
        return f"{value:,.4f}".rstrip("0").rstrip(".")
    if type(value) is int:
        return f"{value:,}"
    return str(value)


def labeled_value(value, unit):
    suffix = "" if value is None else (" " if unit and unit != "%" else "") + unit
    return number(value) + suffix


def section(label):
    p = paragraph(label, 13, INK, True)
    p.style.keepWithNext = True
    p.style.spaceBefore = 13
    p.style.spaceAfter = 6
    return p


def columns(cells, count, background=PAPER):
    rows = [cells[i : i + count] for i in range(0, len(cells), count)]
    return Table(
        rows,
        colWidths=[WIDTH / count] * count,
        splitInRow=1,
        style=TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BACKGROUND", (0, 0), (-1, -1), background),
                ("GRID", (0, 0), (-1, -1), 2, colors.white),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ]
        ),
    )


def settings(catalog, params):
    cells = []
    for c in catalog["controls"]:
        value = params[c["key"]]
        if c["type"] == "select":
            value = next(o["label"] for o in c["options"] if o["value"] == value)
        cells.append(
            [
                paragraph(c["label"], 8, MUTED),
                paragraph(labeled_value(value, c.get("unit", "")), 9, INK, True),
            ]
        )
    count = 2 if len(cells) in (2, 4) else 3
    return columns(cells, count, colors.HexColor("#EFF4F9"))


def metrics(items):
    cells = []
    for metric in items:
        value = labeled_value(metric["value"], metric["unit"])
        cells.append(
            [
                paragraph(metric["label"], 8, MUTED, True),
                paragraph(value, 17, TEAL, True),
                paragraph(metric["detail"], 8, MUTED),
            ]
        )
    return columns(cells, 2)


def axis(values):
    low, high = min(values), max(values)
    if low == high:
        margin = max(1, abs(low) * 0.1)
        low, high = low - margin, high + margin
    target = (high - low) / 4
    scale = 10 ** math.floor(math.log10(target))
    step = next(f * scale for f in (1, 2, 2.5, 5, 10) if f * scale >= target)
    return [i * step for i in range(math.floor(low / step), math.ceil(high / step) + 1)]


def plot(chart):
    """Plot every measurement in engine order. A null always breaks the path."""
    points = chart["points"]
    values = [p[k] for p in points for k in ("a", "b") if p[k] is not None]
    if not values:
        return [
            paragraph("No comparable measurements for these controls.", color=MUTED)
        ]
    graphic = Drawing(WIDTH, 151)
    ticks = axis(values)
    low, high = ticks[0], ticks[-1]
    tick_text = [
        f"{t:,.8g}" if abs(ticks[1] - low) < 0.0001 else number(t) for t in ticks
    ]
    left = max(pdfmetrics.stringWidth(t, "Vera", 7) for t in tick_text) + 10
    right = WIDTH - 4
    for i, text in enumerate(tick_text):
        y = 25 + i * 116 / (len(ticks) - 1)
        graphic.add(Line(left, y, right, y, strokeColor=RULE, strokeWidth=0.7))
        graphic.add(
            String(
                left - 7,
                y - 2,
                text,
                textAnchor="end",
                fontName="Vera",
                fontSize=7,
                fillColor=colors.HexColor(MUTED),
            )
        )
    for key, color in (("b", COPPER), ("a", TEAL)):
        pen = colors.HexColor(color)
        previous = None
        for i, point in enumerate(points):
            if point[key] is None:
                previous = None
                continue
            x = left + (right - left) * (
                i / (len(points) - 1) if len(points) > 1 else 0.5
            )
            y = 25 + 116 * (point[key] - low) / (high - low)
            if previous:
                graphic.add(
                    Line(
                        *previous,
                        x,
                        y,
                        strokeColor=pen,
                        strokeWidth=1.5,
                        strokeDashArray=[4, 2] if key == "b" else None,
                    )
                )
            end = i + 1 == len(points) or points[i + 1][key] is None
            if len(points) <= 20 or previous is None or end:
                graphic.add(Circle(x, y, 1.8, fillColor=pen, strokeColor=None))
            previous = (x, y)
    labels = [points[0]["x"], points[-1]["x"]] if len(points) > 1 else [points[0]["x"]]
    for i, label in enumerate(labels):
        text = label.translate(PRINT)
        while text and pdfmetrics.stringWidth(text, "Vera", 8) > (right - left) * 0.46:
            text = text[:-4] + "..."
        anchor = "middle" if len(labels) == 1 else ("start" if i == 0 else "end")
        x = (left + right) / 2 if len(labels) == 1 else (left if i == 0 else right)
        graphic.add(
            String(
                x,
                8,
                text,
                textAnchor=anchor,
                fontName="Vera",
                fontSize=8,
                fillColor=colors.HexColor(MUTED),
            )
        )
    legend = Table(
        [
            [
                paragraph(chart["a"] + " (solid)", 8, TEAL, True),
                paragraph(chart["b"] + " (dashed)", 8, COPPER, True, align=TA_CENTER),
                paragraph(chart["unit"], 8, MUTED, align=TA_RIGHT),
            ]
        ],
        colWidths=[WIDTH * 0.4, WIDTH * 0.4, WIDTH * 0.2],
    )
    return [legend, graphic]


def evidence(rows):
    if not rows:
        return [paragraph("No matching evidence rows.", color=MUTED)]
    keys = list(rows[0])[:6]
    sample = rows[:8]
    summary = (
        f"Showing the first {len(sample)} of {len(rows):,} rows and "
        f"{len(keys)} of {len(rows[0])} columns in analysis order. "
        "Download the CSV for all returned evidence."
    )
    table = [[paragraph(k, 8, "#FFFFFF", True) for k in keys]]
    for row in sample:
        table.append([paragraph(number(row[k]), 8) for k in keys])
    return [
        paragraph(summary, 9, MUTED),
        Spacer(1, 8),
        Table(
            table,
            colWidths=[WIDTH / len(keys)] * len(keys),
            repeatRows=1,
            splitInRow=1,
            style=TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(INK)),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [PAPER, colors.white]),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("TOPPADDING", (0, 0), (-1, -1), 7),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                    ("LINEBELOW", (0, -1), (-1, -1), 0.6, RULE),
                ]
            ),
        ),
    ]


def pdf_report(catalog, result):
    stream = io.BytesIO()
    title = catalog["title"]
    doc = SimpleDocTemplate(
        stream,
        pagesize=A4,
        title=title,
        author=title,
        leftMargin=MARGIN,
        rightMargin=MARGIN,
        topMargin=55,
        bottomMargin=50,
    )

    def frame(canvas, document):
        left, right = MARGIN + 6, A4[0] - MARGIN - 6
        top = A4[1] - 36
        canvas.setFillColor(colors.HexColor(TEAL))
        canvas.rect(left, top - 1, 12, 9, stroke=0, fill=1)
        canvas.setFont("VeraBd", 8)
        canvas.drawString(left + 20, top, "ANALYSIS REPORT")
        canvas.setFillColor(colors.HexColor(MUTED))
        canvas.setFont("Vera", 8)
        canvas.drawRightString(right, top, "RUN   " + result["run_id"])
        canvas.setStrokeColor(RULE)
        canvas.line(left, 43, right, 43)
        canvas.drawString(left, 28, title[:65].translate(PRINT))
        canvas.drawRightString(right, 28, f"Page {document.page}")

    story = [
        paragraph(title, 21, INK, True),
        Spacer(1, 4),
        paragraph(catalog["description"], 10, MUTED),
        section("Selected controls"),
        settings(catalog, result["params"]),
        section("Results"),
        metrics(result["metrics"]),
        KeepTogether([section(result["chart"]["title"]), *plot(result["chart"])]),
        Spacer(1, 8),
        paragraph(result["note"], 9, MUTED),
        PageBreak(),
        paragraph("Supporting evidence", 19, INK, True),
        Spacer(1, 5),
        *evidence(result["rows"]),
        section("Method"),
    ]
    for method in catalog["methods"]:
        story.extend([paragraph(method, 9, MUTED), Spacer(1, 6)])
    story.extend(
        [
            section("Data source"),
            paragraph(catalog["source"], 10, INK, True),
            paragraph(catalog["snapshot"], 9, MUTED),
            Spacer(1, 4),
            paragraph(catalog["source_url"], 8, TEAL, url=catalog["source_url"]),
        ]
    )
    doc.build(story, onFirstPage=frame, onLaterPages=frame)
    return stream.getvalue()
