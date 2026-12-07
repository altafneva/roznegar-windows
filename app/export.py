"""Export months of the calendar (holidays + notes) as a printable PDF page or a styled Excel workbook."""
from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

from PySide6.QtCore import QMarginsF, QRectF, Qt, QUrl
from PySide6.QtGui import (QColor, QDesktopServices, QFont, QFontMetrics, QPageLayout, QPageSize, QPainter,
                           QPainterPath, QPdfWriter, QPen)
from PySide6.QtWidgets import (QCheckBox, QButtonGroup, QComboBox, QDialog, QFileDialog, QHBoxLayout, QLabel,
                               QMessageBox, QPushButton, QRadioButton, QVBoxLayout)

from . import calview, holidays, repeat
from .i18n import is_fa, layout_dir, tr
from .util import fa, sat_index, week_col, week_head, weekday_full, weekday_short

NAVY, TEAL, AMBER, CREAM, RED = "#1E2430", "#2BA7A0", "#F2A33A", "#F4F1EA", "#D6454B"
FONT = "Vazirmatn"


# ------------------------------------------------------------------ data
def month_data(store, cal: str, y: int, m: int, adj: int = 0):
    """{'days': [date], 'info': {date: {'hol': [str], 'notes': [(Note, done)]}}}"""
    days = calview.month_days(cal, y, m, adj)
    info = {}
    for d in days:
        notes = [(n, store.is_done(n, d)) for n in store.notes_for(d, adj)]
        info[d] = {"hol": holidays.holidays_for(d, adj), "notes": notes}
    return {"days": days, "info": info}


def month_list(cal: str, y: int, m: int, scope: str):
    if scope == "year":
        return [(y, i) for i in range(1, 13)]
    return [(y, m)]


def status_text(store, n) -> str:
    if n.dropped:
        return tr("دیگر علاقه‌ای ندارم", "Not interested")
    if not n.repeating and store.is_done(n, n.start):
        return tr("انجام شد", "Done")
    return tr("فعال", "Active")


def day_label(cal: str, d: date, adj: int) -> str:
    y, m, dd = calview.ymd(cal, d, adj)
    return f"{calview.num(cal, dd)} {calview.month_name(cal, m)} {calview.num(cal, y)}"


# ------------------------------------------------------------------ PDF
class _Page:
    """Small drawing helper: Persian pages run right-to-left, English pages left-to-right (mirrored)."""

    def __init__(self, p: QPainter, W: int, H: int):
        self.p, self.W, self.H = p, W, H
        self.mirror = not is_fa()

    def mr(self, r: QRectF) -> QRectF:
        return QRectF(self.W - r.right(), r.y(), r.width(), r.height()) if self.mirror else r

    def rect(self, r, fill=None, pen=None, radius=0, width=1.0):
        r = self.mr(r)
        self.p.setBrush(QColor(fill) if fill else Qt.BrushStyle.NoBrush)
        self.p.setPen(QPen(QColor(pen), width) if pen else Qt.PenStyle.NoPen)
        if radius:
            self.p.drawRoundedRect(r, radius, radius)
        else:
            self.p.drawRect(r)

    def dot(self, x, y, r, color):
        x = self.W - x if self.mirror else x
        self.p.setPen(Qt.PenStyle.NoPen)
        self.p.setBrush(QColor(color))
        self.p.drawEllipse(QRectF(x - r, y - r, 2 * r, 2 * r))

    def font(self, px, bold=False, strike=False) -> QFont:
        f = QFont(FONT)
        f.setPixelSize(px)
        f.setBold(bold)
        f.setStrikeOut(strike)
        return f

    def text(self, s, r: QRectF, px, color, align=Qt.AlignmentFlag.AlignCenter, bold=False, strike=False, rtl=True,
             elide=True):
        f = self.font(px, bold, strike)
        if elide:
            s = QFontMetrics(f).elidedText(s, Qt.TextElideMode.ElideRight, int(r.width()))
        self.p.setFont(f)
        self.p.setPen(QColor(color))
        flags = int(align)
        left, right = int(Qt.AlignmentFlag.AlignLeft), int(Qt.AlignmentFlag.AlignRight)
        if self.mirror:
            r = self.mr(r)
            if flags & left and not flags & right:
                flags = (flags & ~left) | right
            elif flags & right and not flags & left:
                flags = (flags & ~right) | left
            self.p.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        else:
            self.p.setLayoutDirection(Qt.LayoutDirection.RightToLeft if rtl else Qt.LayoutDirection.LeftToRight)
            if rtl:
                if flags & left and not flags & right:
                    flags = (flags & ~left) | right
                elif flags & right and not flags & left:
                    flags = (flags & ~right) | left
        self.p.drawText(r, flags | int(Qt.TextFlag.TextSingleLine), s)

    def dome(self, x, y, size):
        """The Roznegar dome icon."""
        k = size / 120.0
        p = self.p
        p.save()
        x = self.W - x - size if self.mirror else x
        p.translate(x, y)
        p.scale(k, k)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#2B3345"))
        p.drawRoundedRect(QRectF(0, 0, 120, 120), 26, 26)
        p.setBrush(QColor(AMBER))
        p.drawRect(QRectF(59, 22, 2, 16))
        p.drawEllipse(QRectF(56, 18, 8, 8))
        p.setBrush(QColor(TEAL))
        p.drawPie(QRectF(24, 40, 72, 88), 0, 180 * 16)
        p.setBrush(QColor(CREAM))
        p.drawRoundedRect(QRectF(16, 86, 88, 18), 4, 4)
        p.restore()


def _month_title(cal, y, m):
    return calview.title(cal, y, m)


def _draw_month_page(pg: _Page, store, ss, cal, y, m):
    p, W, H = pg.p, pg.W, pg.H
    adj = ss.data.hijri_adjust
    data = month_data(store, cal, y, m, adj)
    days = data["days"]
    c1, c2 = calview.others(cal)
    rtl = is_fa()
    # header
    pg.rect(QRectF(0, 0, W, 112), NAVY)
    pg.rect(QRectF(0, 112, W, 5), TEAL)
    pg.dome(W - 40 - 64, 24, 64)
    pg.text(_month_title(cal, y, m), QRectF(40, 18, W - 40 - 64 - 90, 56), 42, CREAM, Qt.AlignmentFlag.AlignRight
            | Qt.AlignmentFlag.AlignVCenter, bold=True, rtl=cal != "gregorian" and rtl)
    sub = f"{calview.range_label(c1, days, adj)}   •   {calview.range_label(c2, days, adj)}"
    pg.text(sub, QRectF(40, 74, W - 40 - 64 - 90, 26), 15, "#CFE9E7", Qt.AlignmentFlag.AlignRight
            | Qt.AlignmentFlag.AlignVCenter, rtl=False)
    # weekday header
    left, top = 40, 134
    cw = (W - 80) / 7.0
    right = W - 40
    for c in range(7):
        x = right - (c + 1) * cw
        pg.rect(QRectF(x + 2, top, cw - 4, 30), "#E6F4F3" if c != 6 else "#FBE3E4", radius=8)
        pg.text(week_head(cal, c, True), QRectF(x, top, cw, 30), 14, RED if c == 6 else "#14625E", bold=True)
    rows = -(-(week_col(cal, days[0]) + len(days)) // 7)
    gy = top + 38
    rh = (H - 60 - gy) / rows
    row, last = 0, -1
    for d in days:
        col = week_col(cal, d)
        if col <= last:
            row += 1
        last = col
        info = data["info"][d]
        x = right - (col + 1) * cw
        y0 = gy + row * rh
        cell = QRectF(x + 2, y0 + 2, cw - 4, rh - 4)
        is_hol = bool(info["hol"])
        fill = "#FBE3E4" if is_hol else ("#FDF3F3" if col == 6 else "#FFFFFF")
        pg.rect(cell, fill, "#D9D4C7", 10, 0.9)
        main = calview.ymd(cal, d, adj)[2]
        d1, d2 = calview.ymd(c1, d, adj)[2], calview.ymd(c2, d, adj)[2]
        dc = RED if (col == 6 or is_hol) else NAVY
        pg.text(calview.num(cal, main), QRectF(cell.left() + 8, cell.top() + 4, 48, 32), 26, dc,
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, bold=True, rtl=cal != "gregorian" and rtl)
        pg.text(calview.num(c1, d1), QRectF(cell.left() + 8, cell.top() + 6, 28, 16), 11, "#6B6F7A",
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, rtl=c1 != "gregorian" and rtl)
        pg.text(calview.num(c2, d2), QRectF(cell.left() + 8, cell.top() + 21, 28, 16), 11, "#6B6F7A",
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, rtl=c2 != "gregorian" and rtl)
        ty = cell.top() + 40
        lh = 15
        lines = [("hol", h, None, False) for h in info["hol"]] + \
                [("note", n.text.replace("\n", " "), n.color or ss.data.note_color, done) for n, done in info["notes"]]
        room = max(0, int((cell.bottom() - 4 - ty) // lh))
        shown = lines[:room] if len(lines) <= room else lines[:max(0, room - 1)]
        for kind, text, color, done in shown:
            colr = RED if kind == "hol" else ("#9A9DA6" if done else "#2A2F3A")
            pg.dot(cell.right() - 10, ty + lh / 2, 3, RED if kind == "hol" else color)
            pg.text(text, QRectF(cell.left() + 6, ty, cell.width() - 22, lh), 10.5 if False else 10, colr,
                    Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, strike=done and kind != "hol")
            ty += lh
        if len(lines) > len(shown):
            pg.text(tr(f"+{fa(len(lines) - len(shown))} مورد دیگر", f"+{len(lines) - len(shown)} more"),
                    QRectF(cell.left() + 6, ty, cell.width() - 12, lh), 9.5 if False else 9, "#6B6F7A",
                    Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    _footer(pg)


def _footer(pg: _Page):
    pg.rect(QRectF(40, pg.H - 40, pg.W - 80, 1), "#D9D4C7")
    pg.text(tr("روزنگار", "Roznegar") + "  •  " + datetime.now().strftime("%Y-%m-%d"),
            QRectF(40, pg.H - 36, pg.W - 80, 22), 11, "#8A8D96", Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            rtl=False)


def _draw_list_pages(writer, pg: _Page, store, ss, cal, y, m, first_page_started: bool):
    """Table of the month's holidays and notes; returns after the last page drawn (no trailing page)."""
    adj = ss.data.hijri_adjust
    data = month_data(store, cal, y, m, adj)
    rows = []
    for d in data["days"]:
        info = data["info"][d]
        for h in info["hol"]:
            rows.append((d, h, tr("تعطیل رسمی", "Official holiday"), "", RED, False))
        for n, done in info["notes"]:
            extra = []
            if n.rtime:
                extra.append("⏰ " + n.rtime)
            if n.items:
                extra.append(tr(f"چک‌لیست: {fa(len(n.items))} مورد", f"{len(n.items)} checklist items"))
            rows.append((d, n.text.replace("\n", " "), repeat.describe(n.rule, n.start), " ".join(extra),
                         n.color or ss.data.note_color, done))
    if not rows:
        return False
    p, W, H = pg.p, pg.W, pg.H
    per_page = int((H - 190) // 30)
    pages = [rows[i:i + per_page] for i in range(0, len(rows), per_page)]
    for pi, chunk in enumerate(pages):
        writer.newPage()
        pg.rect(QRectF(0, 0, W, 84), NAVY)
        pg.rect(QRectF(0, 84, W, 4), TEAL)
        pg.dome(W - 40 - 48, 18, 48)
        pg.text(_month_title(cal, y, m) + " — " + tr("فهرست رویدادها و یادداشت‌ها", "Events and notes"),
                QRectF(40, 14, W - 40 - 48 - 70, 56), 26, CREAM, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                bold=True, rtl=False)
        x_r = W - 40
        cols = [(150, tr("تاریخ", "Date")), (470, tr("یادداشت / مناسبت", "Note / occasion")),
                (260, tr("تکرار", "Repeat")), (0, tr("جزئیات", "Details"))]
        used = sum(c[0] for c in cols)
        cols[3] = (W - 80 - used, cols[3][1])
        yy = 106
        x = x_r
        for wdt, label in cols:
            pg.rect(QRectF(x - wdt, yy, wdt, 28), "#E6F4F3")
            pg.text(label, QRectF(x - wdt + 8, yy, wdt - 16, 28), 12, "#14625E", Qt.AlignmentFlag.AlignRight
                    | Qt.AlignmentFlag.AlignVCenter, bold=True)
            x -= wdt
        yy += 28
        for i, (d, text, rep, extra, color, done) in enumerate(chunk):
            if i % 2:
                pg.rect(QRectF(40, yy, W - 80, 30), "#F7F5EF")
            x = x_r
            vals = [day_label(cal, d, adj), text, rep, extra]
            for k, ((wdt, _l), v) in enumerate(zip(cols, vals)):
                if k == 1:
                    pg.dot(x - 12, yy + 15, 4, color)
                    pg.text(v, QRectF(x - wdt + 8, yy, wdt - 32, 30), 12, "#9A9DA6" if done else "#222733",
                            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, strike=done,
                            rtl=cal != "gregorian" and is_fa() if False else True)
                else:
                    pg.text(v, QRectF(x - wdt + 8, yy, wdt - 16, 30), 11.5 if False else 11, "#4A4F5C",
                            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                x -= wdt
            yy += 30
        _footer(pg)
    return True


def export_pdf(path, store, ss, cal: str, months, with_lists: bool = True) -> str:
    writer = QPdfWriter(str(path))
    writer.setResolution(96)
    writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    writer.setPageOrientation(QPageLayout.Orientation.Landscape)
    writer.setPageMargins(QMarginsF(0, 0, 0, 0))
    writer.setTitle(tr("روزنگار", "Roznegar"))
    p = QPainter(writer)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
    W, H = writer.width(), writer.height()
    pg = _Page(p, W, H)
    first = True
    for (y, m) in months:
        if not first:
            writer.newPage()
        first = False
        _draw_month_page(pg, store, ss, cal, y, m)
        if with_lists:
            _draw_list_pages(writer, pg, store, ss, cal, y, m, True)
    p.end()
    return str(path)


# ------------------------------------------------------------------ Excel
def export_excel(path, store, ss, cal: str, months) -> str:
    from openpyxl import Workbook
    from openpyxl.cell.rich_text import CellRichText, TextBlock
    from openpyxl.cell.text import InlineFont
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    adj = ss.data.hijri_adjust
    rtl = is_fa()
    ui_font = "Tahoma" if rtl else "Calibri"
    thin = Side(style="thin", color="D9D4C7")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    navy = PatternFill("solid", fgColor=NAVY[1:])
    teal_l = PatternFill("solid", fgColor="E6F4F3")
    red_l = PatternFill("solid", fgColor="FBE3E4")
    fri = PatternFill("solid", fgColor="FDF3F3")
    white = PatternFill("solid", fgColor="FFFFFF")
    zebra = PatternFill("solid", fgColor="F7F5EF")

    def rgb(hex_):
        return (hex_ or "#2A2F3A").lstrip("#").upper()

    wb = Workbook()
    wb.remove(wb.active)
    c1, c2 = calview.others(cal)
    names = set()
    for (y, m) in months:
        data = month_data(store, cal, y, m, adj)
        days = data["days"]
        base = calview.title(cal, y, m)
        title = base[:28]
        while title in names:
            title += "_"
        names.add(title)
        ws = wb.create_sheet(title)
        ws.sheet_view.rightToLeft = rtl
        ws.sheet_view.showGridLines = False
        ws.sheet_properties.tabColor = "2BA7A0"
        ws.page_setup.orientation = "landscape"
        ws.page_setup.paperSize = ws.PAPERSIZE_A4
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 1
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        for c in range(1, 8):
            ws.column_dimensions[get_column_letter(c)].width = 24
        ws.merge_cells("A1:G1")
        t = ws["A1"]
        t.value = base
        t.font = Font(name=ui_font, size=26, bold=True, color="F4F1EA")
        t.fill = navy
        t.alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[1].height = 48
        ws.merge_cells("A2:G2")
        s = ws["A2"]
        s.value = f"{calview.range_label(c1, days, adj)}   •   {calview.range_label(c2, days, adj)}"
        s.font = Font(name=ui_font, size=11, color="CFE9E7")
        s.fill = navy
        s.alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[2].height = 22
        for c in range(7):
            cell = ws.cell(row=3, column=c + 1, value=week_head(cal, c, True))
            cell.font = Font(name=ui_font, size=12, bold=True, color=RED[1:] if c == 6 else "14625E")
            cell.fill = red_l if c == 6 else teal_l
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border = border
        ws.row_dimensions[3].height = 24
        rows = -(-(week_col(cal, days[0]) + len(days)) // 7)
        for r in range(rows):
            ws.row_dimensions[4 + r].height = 96
            for c in range(7):
                cell = ws.cell(row=4 + r, column=c + 1)
                cell.border = border
                cell.fill = white
        row, last = 0, -1
        for d in days:
            col = week_col(cal, d)
            if col <= last:
                row += 1
            last = col
            info = data["info"][d]
            main = calview.ymd(cal, d, adj)[2]
            d1, d2 = calview.ymd(c1, d, adj)[2], calview.ymd(c2, d, adj)[2]
            red = col == 6 or bool(info["hol"])
            rich = CellRichText()
            rich.append(TextBlock(InlineFont(rFont=ui_font, sz=18, b=True, color=RED[1:] if red else NAVY[1:]),
                                  calview.num(cal, main)))
            rich.append(TextBlock(InlineFont(rFont=ui_font, sz=9, color="8A8D96"),
                                  f"   {calview.num(c1, d1)} · {calview.num(c2, d2)}\n"))
            for h in info["hol"]:
                rich.append(TextBlock(InlineFont(rFont=ui_font, sz=9, b=True, color=RED[1:]), h + "\n"))
            for n, done in info["notes"]:
                rich.append(TextBlock(InlineFont(rFont=ui_font, sz=9, strike=done,
                                                 color="9A9DA6" if done else rgb(n.color or ss.data.note_color)),
                                      "• " + n.text.replace("\n", " ") + "\n"))
            cell = ws.cell(row=4 + row, column=col + 1)
            cell.value = rich
            cell.alignment = Alignment(wrap_text=True, vertical="top", horizontal="right" if rtl else "left")
            cell.fill = red_l if info["hol"] else (fri if col == 6 else white)
        ws.print_area = f"A1:G{3 + rows}"
        ws.freeze_panes = "A4"

    # --- all notes sheet
    ws = wb.create_sheet(tr("همه‌ی یادداشت‌ها", "All notes"))
    ws.sheet_view.rightToLeft = rtl
    ws.sheet_properties.tabColor = "F2A33A"
    heads = [tr("تاریخ شروع (اصلی)", "Start date (main)"), calview.cal_name("solar"), calview.cal_name("gregorian"),
             calview.cal_name("hijri"), tr("یادداشت", "Note"), tr("چک‌لیست", "Checklist"), tr("تکرار", "Repeat"),
             tr("یادآوری", "Reminder"), tr("وضعیت", "Status")]
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(heads))
    ws["A1"].value = tr("همه‌ی یادداشت‌ها", "All notes")
    ws["A1"].font = Font(name=ui_font, size=20, bold=True, color="F4F1EA")
    ws["A1"].fill = navy
    ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 38
    for i, h in enumerate(heads):
        c = ws.cell(row=2, column=i + 1, value=h)
        c.font = Font(name=ui_font, size=11, bold=True, color="14625E")
        c.fill = teal_l
        c.alignment = Alignment(horizontal="center", vertical="center")
        c.border = border
    for i, n in enumerate(sorted(store.notes, key=lambda n: n.greg)):
        d = n.start
        vals = [day_label(cal, d, adj), day_label("solar", d, adj), day_label("gregorian", d, adj),
                day_label("hijri", d, adj), n.text.replace("\n", " "), "، ".join(n.items) if rtl else ", ".join(n.items),
                repeat.describe(n.rule, d), n.rtime, status_text(store, n)]
        for k, v in enumerate(vals):
            c = ws.cell(row=3 + i, column=k + 1, value=v)
            c.font = Font(name=ui_font, size=10, color=rgb(n.color) if k == 4 and n.color else "222733",
                          strike=(k == 4 and (n.dropped)))
            c.alignment = Alignment(vertical="center", wrap_text=True, horizontal="right" if rtl else "left")
            c.border = border
            c.fill = zebra if i % 2 else white
    for i, wdt in enumerate([20, 18, 18, 20, 44, 30, 34, 11, 16]):
        ws.column_dimensions[get_column_letter(i + 1)].width = wdt
    ws.freeze_panes = "A3"
    ws.auto_filter.ref = f"A2:{get_column_letter(len(heads))}{2 + max(1, len(store.notes))}"
    wb.save(str(path))
    return str(path)


# ------------------------------------------------------------------ dialog
class ExportDialog(QDialog):
    def __init__(self, store, ss, view, parent=None):
        super().__init__(parent)
        self.store, self.ss, self.view = store, ss, view
        self.setWindowTitle(tr("خروجی گرفتن", "Export"))
        self.setLayoutDirection(layout_dir())
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        self.resize(520, 360)
        cal = ss.data.primary_cal
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(tr("تقویم و یادداشت‌ها را برای چاپ یا ویرایش ذخیره کنید:",
                                "Save the calendar and your notes for printing or editing:")))
        row = QHBoxLayout()
        row.addWidget(QLabel(tr("قالب:", "Format:")))
        self.fmt = QComboBox()
        self.fmt.addItem(tr("PDF (صفحه‌ی چاپی)", "PDF (printable page)"), "pdf")
        self.fmt.addItem(tr("اکسل (xlsx)", "Excel (xlsx)"), "xlsx")
        self.fmt.addItem(tr("فایل تقویم (ics) برای گوگل، اوت‌لوک، اپل و…", "Calendar file (.ics) for Google, Outlook, Apple…"), "ics")
        self.fmt.addItem(tr("کارها (csv) برای Todoist", "Tasks (.csv) for Todoist"), "todoist")
        self.fmt.addItem(tr("کارها (csv) برای TickTick", "Tasks (.csv) for TickTick"), "ticktick")
        self.fmt.currentIndexChanged.connect(self._fmt_changed)
        row.addWidget(self.fmt, 1)
        lay.addLayout(row)
        row = QHBoxLayout()
        row.addWidget(QLabel(tr("بازه:", "Range:")))
        self.scope = QComboBox()
        y, m = view
        self.scope.addItem(tr(f"ماه نمایش‌داده‌شده ({calview.title(cal, y, m)})",
                              f"Month shown ({calview.title(cal, y, m)})"), "month")
        self.scope.addItem(tr(f"کل سال {calview.num(cal, y)}", f"Whole year {calview.num(cal, y)}"), "year")
        self.scope.addItem(tr("از امروز تا ۳ ماه بعد", "From today, next 3 months"), "next3")
        self.scope.addItem(tr("از امروز تا یک سال بعد", "From today, next 12 months"), "next12")
        row.addWidget(self.scope, 1)
        lay.addLayout(row)
        row = QHBoxLayout()
        row.addWidget(QLabel(tr("تقویم اصلی:", "Main calendar:")))
        self.cal = QComboBox()
        for c in calview.CALS:
            self.cal.addItem(calview.cal_name(c), c)
        self.cal.setCurrentIndex(calview.CALS.index(cal))
        row.addWidget(self.cal, 1)
        lay.addLayout(row)
        self.hol = QCheckBox(tr("مناسبت‌های رسمی هم در فایل تقویم باشد", "Include official holidays in the calendar file"))
        lay.addWidget(self.hol)
        self.note = QLabel(tr("یادداشت‌های تکرارشونده برای هر بار تکرار در بازه‌ی انتخابی، جداگانه نوشته می‌شوند. "
                              "یادداشت‌های انجام‌شده در فایل کارها نمی‌آیند.",
                              "Repeating notes are written once per occurrence in the chosen range. "
                              "Notes already done are left out of the task files."))
        self.note.setWordWrap(True)
        self.note.setStyleSheet("color: #888;")
        lay.addWidget(self.note)
        lay.addStretch(1)
        self._fmt_changed()
        row = QHBoxLayout()
        go = QPushButton(tr("ساخت فایل…", "Create file…"))
        go.setDefault(True)
        go.clicked.connect(self._go)
        close = QPushButton(tr("بستن", "Close"))
        close.clicked.connect(self.accept)
        row.addWidget(go)
        row.addStretch(1)
        row.addWidget(close)
        lay.addLayout(row)

    def _fmt_changed(self):
        ext = self.fmt.currentData()
        task = ext in ("ics", "todoist", "ticktick")
        self.hol.setVisible(ext == "ics")
        self.note.setVisible(task)
        self.cal.setEnabled(not task)
        for i in range(self.scope.count()):                  # "next N months" only for the exchange formats
            it = self.scope.model().item(i)
            ok = task or self.scope.itemData(i) in ("month", "year")
            it.setEnabled(ok)
        if not self.scope.model().item(self.scope.currentIndex()).isEnabled():
            self.scope.setCurrentIndex(self.scope.findData("next12" if task else "month"))
        elif task and self.scope.currentData() == "month":
            self.scope.setCurrentIndex(self.scope.findData("next12"))

    def _range(self, cal):
        from datetime import timedelta
        adj = self.ss.data.hijri_adjust
        sc = self.scope.currentData()
        today = date.today()
        if sc == "next3":
            return today, today + timedelta(days=92)
        if sc == "next12":
            return today, today + timedelta(days=365)
        y, m = self.view
        if cal != self.ss.data.primary_cal:
            d = calview.first_of_month(self.ss.data.primary_cal, y, m, adj)
            y, m, _ = calview.ymd(cal, d, adj)
        ms = month_list(cal, y, m, sc)
        first = calview.month_days(cal, *ms[0], adj)[0]
        last = calview.month_days(cal, *ms[-1], adj)[-1]
        return first, last

    def _go_tasks(self, ext):
        from . import export_tasks
        cal = self.ss.data.primary_cal
        start, end = self._range(cal)
        name = {"ics": "Roznegar.ics", "todoist": "Roznegar-todoist.csv", "ticktick": "Roznegar-ticktick.csv"}[ext]
        flt = "Calendar (*.ics)" if ext == "ics" else "CSV (*.csv)"
        path, _ = QFileDialog.getSaveFileName(self, tr("ذخیره", "Save"), str(Path.home() / "Documents" / name), flt)
        if not path:
            return
        adj = self.ss.data.hijri_adjust
        try:
            if ext == "ics":
                export_tasks.export_ics(path, self.store, adj, start, end, self.hol.isChecked())
            elif ext == "todoist":
                export_tasks.export_todoist(path, self.store, adj, start, end)
            else:
                export_tasks.export_ticktick(path, self.store, adj, start, end)
        except PermissionError:
            QMessageBox.warning(self, tr("خطا", "Error"), tr("فایل را نمی‌توان نوشت؛ شاید در برنامه‌ی دیگری باز است.",
                                                            "Cannot write the file; it may be open in another program."))
            return
        QMessageBox.information(self, tr("خروجی گرفتن", "Export"), tr("فایل ساخته شد:\n", "File created:\n") + path)

    def _go(self):
        if self.fmt.currentData() in ("ics", "todoist", "ticktick"):
            self._go_tasks(self.fmt.currentData())
            return
        cal = self.cal.currentData()
        y, m = self.view
        if cal != self.ss.data.primary_cal:             # the shown month is in the main calendar: convert
            d = calview.first_of_month(self.ss.data.primary_cal, y, m, self.ss.data.hijri_adjust)
            y, m, _ = calview.ymd(cal, d, self.ss.data.hijri_adjust)
        months = month_list(cal, y, m, self.scope.currentData())
        ext = self.fmt.currentData()
        stem = f"Roznegar-{y}-{m:02d}" if self.scope.currentData() == "month" else f"Roznegar-{y}"
        flt = "PDF (*.pdf)" if ext == "pdf" else "Excel (*.xlsx)"
        path, _ = QFileDialog.getSaveFileName(self, tr("ذخیره", "Save"), str(Path.home() / "Documents" / f"{stem}.{ext}"),
                                              flt)
        if not path:
            return
        try:
            if ext == "pdf":
                export_pdf(path, self.store, self.ss, cal, months)
            else:
                export_excel(path, self.store, self.ss, cal, months)
        except PermissionError:
            QMessageBox.warning(self, tr("خطا", "Error"), tr("فایل را نمی‌توان نوشت؛ شاید در برنامه‌ی دیگری باز است.",
                                                            "Cannot write the file; it may be open in another program."))
            return
        except Exception as ex:  # noqa: BLE001
            QMessageBox.warning(self, tr("خطا", "Error"), str(ex))
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(path))
        QMessageBox.information(self, tr("خروجی گرفتن", "Export"), tr("فایل ساخته شد:\n", "File created:\n") + path)
