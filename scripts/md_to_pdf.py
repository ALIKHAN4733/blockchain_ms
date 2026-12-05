"""Render docs/USECASE_DESIGN.md to a printable PDF (fpdf2, no native deps)."""

from __future__ import annotations

import re
import sys
from pathlib import Path

from fpdf import FPDF

ROOT = Path(__file__).parent.parent


class Doc(FPDF):
    def header(self):
        if self.page_no() == 1:
            return
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(130, 130, 130)
        self.cell(0, 6, "Blockchain-Governed Agent Referral - Design", align="R")
        self.ln(6)
        self.set_text_color(0, 0, 0)

    def footer(self):
        self.set_y(-12)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(130, 130, 130)
        self.cell(0, 6, f"Page {self.page_no()}", align="C")


REPLACE = {
    "—": "-", "–": "-", "→": "->", "◀": "<", "▶": ">", "▲": "^", "▼": "v",
    "│": "|", "├": "+", "└": "+", "─": "-", "┌": "+", "┐": "+", "┘": "+",
    "•": "*", "…": "...", "✓": "[OK]", "≠": "!=", "∅": "{}", "∈": " in ",
    "≥": ">=", "≤": "<=", "✗": "[X]", "⟶": "->", "⇒": "=>",
    "“": '"', "”": '"', "‘": "'", "’": "'", " ": " ",
}


def _norm(s: str) -> str:
    for k, v in REPLACE.items():
        s = s.replace(k, v)
    return s.encode("latin-1", "replace").decode("latin-1")


def _mc(pdf, h, text):
    pdf.set_x(pdf.l_margin)
    pdf.multi_cell(w=0, h=h, text=text)


def render(md: str, out: Path):
    pdf = Doc(orientation="P", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.set_margins(18, 18, 18)
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 20)
    _mc(pdf, 10, _norm("Blockchain-Governed Agent Referral"))
    pdf.set_font("Helvetica", "", 12)
    pdf.set_text_color(80, 80, 80)
    _mc(pdf, 6, _norm("Design document - Triage / Specialist / Scheduling"))
    pdf.set_text_color(0, 0, 0)
    pdf.ln(6)

    in_code = False
    in_table = False
    table_rows: list[list[str]] = []

    def flush_table():
        nonlocal table_rows
        if not table_rows:
            return
        headers = table_rows[0]
        rows = [r for r in table_rows[2:]] if len(table_rows) >= 2 else []
        col_count = len(headers)
        page_w = pdf.w - pdf.l_margin - pdf.r_margin
        col_w = page_w / col_count
        pdf.set_font("Helvetica", "B", 9)
        pdf.set_fill_color(230, 230, 240)
        for h in headers:
            pdf.cell(col_w, 7, _norm(h.strip()), border=1, fill=True)
        pdf.ln(7)
        pdf.set_font("Helvetica", "", 9)
        for row in rows:
            y0 = pdf.get_y()
            x0 = pdf.l_margin
            heights = []
            for i, cell in enumerate(row):
                pdf.set_xy(x0 + i * col_w, y0)
                pdf.multi_cell(col_w, 5, _norm(cell.strip()), border=1)
                heights.append(pdf.get_y() - y0)
            pdf.set_y(y0 + max(heights))
        pdf.ln(2)
        table_rows = []

    for raw in md.splitlines():
        line = raw.rstrip()

        if line.startswith("```"):
            if in_code:
                in_code = False
                pdf.ln(2)
            else:
                flush_table()
                in_code = True
                pdf.set_font("Courier", "", 8)
            continue

        if in_code:
            pdf.set_font("Courier", "", 7)
            txt = _norm(line) or " "
            while len(txt) > 110:
                _mc(pdf, 3.5, txt[:110])
                txt = txt[110:]
            _mc(pdf, 3.5, txt)
            continue

        if line.startswith("|") and "|" in line[1:]:
            in_table = True
            cells = [c for c in line.strip("|").split("|")]
            table_rows.append(cells)
            continue
        elif in_table:
            flush_table()
            in_table = False

        if not line.strip():
            pdf.ln(3)
            continue

        if line.startswith("### "):
            pdf.ln(2)
            pdf.set_font("Helvetica", "B", 12)
            _mc(pdf, 6, _norm(line[4:]))
            continue
        if line.startswith("## "):
            pdf.ln(3)
            pdf.set_font("Helvetica", "B", 14)
            _mc(pdf, 7, _norm(line[3:]))
            continue
        if line.startswith("# "):
            pdf.ln(2)
            pdf.set_font("Helvetica", "B", 16)
            _mc(pdf, 8, _norm(line[2:]))
            continue
        if line.startswith("---"):
            y = pdf.get_y() + 2
            pdf.set_draw_color(180, 180, 180)
            pdf.line(pdf.l_margin, y, pdf.w - pdf.r_margin, y)
            pdf.ln(5)
            continue

        bullet = False
        if line.lstrip().startswith(("- ", "* ")):
            bullet = True
            line = line.lstrip()[2:]

        text = re.sub(r"\*\*(.+?)\*\*", r"\1", line)
        text = re.sub(r"`(.+?)`", r"\1", text)
        text = re.sub(r"\*(.+?)\*", r"\1", text)

        pdf.set_font("Helvetica", "", 10)
        text = _norm(text)
        if bullet:
            _mc(pdf, 5, "  * " + text)
        else:
            _mc(pdf, 5, text)

    if in_table:
        flush_table()

    pdf.output(str(out))
    print(f"wrote {out}")


if __name__ == "__main__":
    src = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "docs" / "USECASE_DESIGN.md")
    out = Path(sys.argv[2] if len(sys.argv) > 2 else ROOT / "docs" / "USECASE_DESIGN.pdf")
    render(src.read_text(), out)
