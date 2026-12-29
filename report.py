"""Excel and PDF reports."""
import io
import zipfile
from datetime import date
from xml.sax.saxutils import escape

import pandas as pd
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

import data as D

BLUE, ORANGE, AQUA, INK, MUTED, GRID = "#257de0", "#f47230", "#00b894", "#191919", "#666666", "#e7e7e7"

NOTES = [
    "Rank comes first: students are ordered by average rank, and 1 is the best rank. Absent tests have no rank. "
    "The sheet does not say how many students sat each test.",
    "On some Weekly days the sheet gives one combined rank for the whole paper, repeated under each subject. "
    "It counts once in overall ranks and is left out of subject and chapter ranks.",
    "Every average is the mean of test percentages, so each test counts equally. "
    "'Marks-weighted %' is total marks divided by total possible marks.",
    "Class average and class highest are shown as a percentage of the paper total. The sheet gives them in marks; "
    "the paper total is worked out from marks and percentage.",
    "Class comparisons use only tests that have a class average. Biology has none in the sheet, and its "
    "Highest_Mark column is the paper total, so Biology is left out of every class comparison.",
    "Zero marks are read as absent. A test where every listed student has zero is read as not held.",
]

TEST_COLS = {"Date": "Date", "Name": "Name", "Course": "Course", "Subject": "Subject", "Chapter": "Chapter",
             "Topic": "Topic (as entered)", "Exam_Type": "Exam type", "Status": "Status", "Rank": "Rank", "RankType": "Rank covers", "Marks": "Marks",
             "Total": "Paper total", "Pct": "Student %", "ClassAvgPct": "Class avg %",
             "HighestPct": "Class highest %", "VsAvg": "Gap to class avg", "ToHighest": "Gap to highest",
             "Suspect": "Possible copy"}


def test_table(d):
    t = d[list(TEST_COLS)].rename(columns=TEST_COLS)
    t["Possible copy"] = t["Possible copy"].map({True: "Check", False: ""})
    t.loc[t.Status != "Present", ["Student %", "Gap to class avg", "Gap to highest"]] = None
    return t




def clean_sheet(d):
    """The corrected sheet in the original column layout, plus Chapter and Total_Marks.

    It can be uploaded to the dashboard again."""
    d = d.sort_values(["Course", "Name", "Date", "SheetRow"])
    return pd.DataFrame({
        "id": range(1, len(d) + 1), "Name": d.Name, "Course": d.Course, "Month": d.Date.dt.strftime("%B"),
        "Date": d.Date.dt.strftime("%d-%m-%Y"), "Subject": d.Subject, "Topic": d.Topic,
        "Rank": d.Rank.fillna(0).astype(int), "Percentage": d.Pct.round(2), "Marks": d.Marks,
        "Average_Marks": d.Average_Marks, "Highest_Mark": d.Highest_Mark, "Exam_Type": d.Exam_Type,
        "created_at": "", "Att": d.Status, "Rank_Type": d.RankType, "Chapter": d.Chapter, "Total_Marks": d.Total.round(2),
    })


def clean_excel(d, issues):
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="xlsxwriter") as xl:
        head = xl.book.add_format(dict(bold=True, bg_color="#1757ac", font_color="white"))
        for name, t in {"Clean sheet": clean_sheet(d), "Changes made": issues}.items():
            t.to_excel(xl, sheet_name=name, index=False)
            ws = xl.sheets[name]
            for c, col in enumerate(t.columns):
                ws.write(0, c, col, head)
                longest = max([len(str(x)) for x in t[col].dropna()] or [0])
                ws.set_column(c, c, min(max(longest, len(col)) + 3, 70))
            ws.freeze_panes(1, 2)
            ws.autofilter(0, 0, max(len(t), 1), len(t.columns) - 1)
    return buf.getvalue()


def by_rank(t):
    return t.sort_values(["Course", "Average rank"], na_position="last").reset_index(drop=True)


def tables(d, zero=False):
    """Every analysis table, in report order."""
    return {
        "Student summary": by_rank(D.summary(d, ["Name", "Course"], zero)),
        "By subject": D.summary(d, ["Name", "Subject"], zero),
        "By chapter": D.summary(d, ["Name", "Subject", "Chapter"], zero),
        "By month": D.summary(d, ["Name", "Month"], zero),
        "Month and subject": D.summary(d, ["Name", "Subject", "Month"], zero),
        "DCT vs Weekly": D.summary(d, ["Name", "Exam_Type"], zero).rename(columns={"Exam_Type": "Exam type"}),
        "Recent trend": D.trend(d, absent_as_zero=zero),
        "All tests": test_table(d),
    }


def excel(d, issues, scope, zero=False):
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="xlsxwriter", datetime_format="dd-mmm-yyyy") as xl:
        wb = xl.book
        head = wb.add_format(dict(bold=True, bg_color="#1757ac", font_color="white", text_wrap=True,
                                  valign="vcenter", border=0))
        num, day, mon = (wb.add_format({"num_format": f}) for f in ("0.0", "dd-mmm-yyyy", "mmm yyyy"))
        wrap, title = wb.add_format(dict(text_wrap=True, valign="top")), wb.add_format(dict(bold=True, font_size=15))
        about = wb.add_worksheet("About")
        about.set_column(0, 0, 110, wrap)
        about.write(0, 0, "Student performance report", title)
        for i, line in enumerate([f"Created {date.today():%d %b %Y}", f"Includes: {scope}", "", *NOTES], 1):
            about.write(i, 0, line, wrap)
        for name, t in {**tables(d, zero), "Data checks": issues}.items():
            t.to_excel(xl, sheet_name=name, index=False, startrow=1, header=False)
            ws = xl.sheets[name]
            ws.set_row(0, 32)
            for c, col in enumerate(t.columns):
                ws.write(0, c, col, head)
                body = t[col].dropna()
                longest = max([len(str(x)) for x in body.head(400)] or [0])
                if pd.api.types.is_datetime64_any_dtype(t[col]):
                    ws.set_column(c, c, 12, mon if col == "Month" else day)
                elif pd.api.types.is_float_dtype(t[col]):
                    ws.set_column(c, c, 12, None if (body % 1 == 0).all() else num)
                else:
                    ws.set_column(c, c, min(max(longest + 2, 11), 60))
                if len(t) and col in ("Average %", "Student %"):
                    ws.conditional_format(1, c, len(t), c, {"type": "data_bar", "bar_color": "#9dc8f7",
                                          "bar_solid": True, "min_type": "num", "max_type": "num",
                                          "min_value": 0, "max_value": 100})
                if len(t) and col.startswith(("Gap to class", "Change", "Places")):
                    for crit, colr in ((">", "#006c10"), ("<", "#b42525")):
                        ws.conditional_format(1, c, len(t), c, {"type": "cell", "criteria": crit, "value": 0,
                                              "format": wb.add_format({"font_color": colr})})
            ws.freeze_panes(1, 1 if name != "All tests" else 2)
            if len(t):
                ws.autofilter(0, 0, len(t), len(t.columns) - 1)
        s = xl.sheets["Student summary"]
        t = by_rank(D.summary(d, ["Name", "Course"], zero))
        if len(t):
            c = t.columns.get_loc("Average rank")
            rc = wb.add_chart({"type": "bar"})
            rc.add_series({"name": "Average rank", "categories": ["Student summary", 1, 0, len(t), 0],
                           "values": ["Student summary", 1, c, len(t), c], "fill": {"color": BLUE}, "gap": 80,
                           "data_labels": {"value": True, "num_format": "0.0"}})
            rc.set_title({"name": "Average rank (1 is best)", "name_font": {"size": 11}})
            rc.set_y_axis({"reverse": True})
            rc.set_x_axis({"visible": False, "major_gridlines": {"visible": False}})
            rc.set_legend({"none": True})
            rc.set_size({"width": 480, "height": 320})
            s.insert_chart(len(t) + 3, 0, rc)
            ch = wb.add_chart({"type": "column"})
            for col, colr in (("Student avg % (compared)", BLUE), ("Class avg %", ORANGE), ("Class highest %", AQUA)):
                c = t.columns.get_loc(col)
                ch.add_series({"name": ["Student summary", 0, c], "categories": ["Student summary", 1, 0, len(t), 0],
                               "values": ["Student summary", 1, c, len(t), c], "fill": {"color": colr}, "gap": 80})
            ch.set_title({"name": "Student, class average and class highest (tests with class data)",
                          "name_font": {"size": 11}})
            ch.set_y_axis({"min": 0, "max": 100, "major_gridlines": {"visible": True, "line": {"color": GRID}}})
            ch.set_legend({"position": "bottom"})
            ch.set_size({"width": 720, "height": 320})
            s.insert_chart(len(t) + 3, 7, ch)
    return buf.getvalue()


# ------------------------------------------------------------------------ PDF
def _fig(w, h):
    f = Figure(figsize=(w, h), dpi=170)
    FigureCanvasAgg(f)
    ax = f.add_subplot()
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.spines["bottom"].set_color("#c2c2c2")
    ax.tick_params(length=0, labelsize=8, colors=MUTED)
    ax.set_axisbelow(True)
    return f, ax


def _img(f, w):
    b = io.BytesIO()
    f.tight_layout()
    f.savefig(b, format="png", facecolor="white")
    b.seek(0)
    fw, fh = f.get_size_inches()
    return Image(b, width=w, height=w * fh / fw)


def _bars(t, label, w):
    f, ax = _fig(7.2, 2.7)
    series = [("Student avg % (compared)", "Student", BLUE), ("Class avg %", "Class average", ORANGE),
              ("Class highest %", "Class highest", AQUA)]
    for k, (col, name, c) in enumerate(series):
        xs = [i + (k - 1) * .24 for i in range(len(t))]
        ax.bar(xs, t[col], width=.21, color=c, label=name)
        for x, v in zip(xs, t[col]):
            if pd.notna(v):
                ax.text(x, v + 1.5, f"{v:.0f}", ha="center", fontsize=7.5, color=INK)
    ax.set_xticks(range(len(t)), t[label])
    ax.set_xlim(-.6, len(t) - .4)
    ax.set_ylim(0, 112)
    ax.set_yticks(range(0, 101, 25), [f"{v}%" for v in range(0, 101, 25)])
    ax.grid(axis="y", color=GRID, lw=.6)
    ax.legend(ncol=3, frameon=False, fontsize=8, loc="lower left", bbox_to_anchor=(0, 1), labelcolor=MUTED)
    return _img(f, w)


def _rank_months(t, w):
    f, ax = _fig(7.2, 2.3)
    x, y = list(range(len(t))), t["Average rank"]
    ax.plot(x, y, color=BLUE, lw=2, marker="o", ms=5)
    for i, v in zip(x, y):
        ax.annotate(f"{v:.1f}", (i, v), (0, 7), textcoords="offset points", ha="center", fontsize=8, color=INK)
    ax.set_xticks(x, [m.strftime("%b %Y") for m in t.Month])
    ax.set_xlim(-.3, len(t) - .7)
    hi = max(10, y.max() * 1.15)
    ax.set_ylim(hi, 1 - hi * .16)
    ax.set_yticks([1] + [v for v in (range(5, int(hi) + 1, 5) if hi <= 20 else range(10, int(hi) + 1, 10))])
    ax.grid(axis="y", color=GRID, lw=.6)
    return _img(f, w)


def _months(t, w):
    f, ax = _fig(7.2, 2.5)
    x = range(len(t))
    for col, name, c in (("Student avg % (compared)", "Student", BLUE), ("Class avg %", "Class average", ORANGE)):
        ax.plot(x, t[col], color=c, lw=2, marker="o", ms=5, label=name)
        for i, v in zip(x, t[col]):
            if i in (0, len(t) - 1) and pd.notna(v):
                other = t["Class avg %" if name == "Student" else "Student avg % (compared)"].iloc[i]
                ax.annotate(f"{v:.0f}%", (i, v), (0, 7 if v > other or (v == other and name == "Student") else -14), textcoords="offset points", ha="center", fontsize=8, color=INK)
    ax.set_xticks(list(x), [m.strftime("%b %Y") for m in t.Month])
    ax.set_xlim(-.3, len(t) - .7)
    ax.set_ylim(0, 112)
    ax.set_yticks(range(0, 101, 25), [f"{v}%" for v in range(0, 101, 25)])
    ax.grid(axis="y", color=GRID, lw=.6)
    ax.legend(ncol=2, frameon=False, fontsize=8, loc="lower left", bbox_to_anchor=(0, 1), labelcolor=MUTED)
    return _img(f, w)


def _fmt(v, kind="1"):
    if v is None or pd.isna(v):
        return "-"
    return {"1": f"{v:.1f}", "0": f"{v:.0f}", "+": f"{v:+.1f}"}[kind] if not isinstance(v, str) else v


def pdf_zip(sets, zero=False, log=True):
    """ZIP with one PDF per student for each (folder, data, scope) in `sets`."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for folder, d, scope in sets:
            for n in sorted(D.scored(d, zero).Name.unique()):
                z.writestr(f"{folder}/{n.replace(' ', '_')}_{folder.replace(' ', '_')}.pdf",
                           pdf(d, [n], scope, zero, log, folder))
    return buf.getvalue()


def pdf(d, names, scope, zero=False, log=True, title=""):
    buf = io.BytesIO()
    ss = getSampleStyleSheet()
    body = ParagraphStyle("b", parent=ss["Normal"], fontSize=9, leading=12.5, textColor=INK)
    small = ParagraphStyle("s", parent=body, fontSize=7.5, leading=9.5)
    muted = ParagraphStyle("m", parent=body, fontSize=8, leading=11, textColor=MUTED)
    h1 = ParagraphStyle("h1", parent=ss["Heading1"], fontSize=18, leading=22, textColor=INK, spaceAfter=2)
    h2 = ParagraphStyle("h2", parent=ss["Heading2"], fontSize=11.5, textColor=INK, spaceBefore=9, spaceAfter=4)
    W = A4[0] - 32 * mm
    P = lambda t, s=body: Paragraph(escape(str(t)), s)

    def table(head, rows, widths, left=1):
        t = Table([[P(h, ParagraphStyle("th", parent=small, textColor=colors.white, alignment=0 if i < left else 2))
                    for i, h in enumerate(head)]] + rows, colWidths=[W * x / sum(widths) for x in widths], repeatRows=1)
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1757ac")), ("FONTSIZE", (0, 1), (-1, -1), 7.8),
            ("ALIGN", (left, 0), (-1, -1), "RIGHT"), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TEXTCOLOR", (0, 1), (-1, -1), colors.HexColor(INK)),
            ("LINEBELOW", (0, 1), (-1, -1), .4, colors.HexColor(GRID)),
            ("TOPPADDING", (0, 0), (-1, -1), 2.6), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.6)]))
        return t

    def stats(t, label, title, wide=24):
        cols = [("Tests taken", "Taken", "0"), ("Average rank", "Avg rank", "1"), ("Median rank", "Median rank", "0"),
                ("Best rank", "Best rank", "0"), ("Top-10 ranks", "Top-10 ranks", "0"), ("Average %", "Avg %", "1"),
                ("Class avg %", "Class avg %", "1"), ("Gap to class avg", "Gap to class*", "+"),
                ("Gap to highest", "Gap to highest", "1")]
        rows = [[P(r[label] if not isinstance(r[label], pd.Timestamp) else f"{r[label]:%b %Y}", small)]
                + [_fmt(r[c], k) for c, _, k in cols] for r in t.to_dict("records")]
        return table([title] + [c[1] for c in cols], rows, [wide] + [10] * len(cols))

    el = []
    everyone = D.summary(d[d.Name.isin(names)], ["Name", "Course"], zero)
    if len(names) > 1:
        el += [P("Student performance report", h1), P(f"{scope}. Created {date.today():%d %b %Y}.", muted)]
        for course, t in everyone.groupby("Course"):
            t = t.sort_values("Average rank")
            el += [P(f"{course} students", h2), stats(t, "Name", "Student"), Spacer(1, 4)]
            if t["Class avg %"].notna().any():
                el += [_bars(t, "Name", W)]
        el += [Spacer(1, 6), P("* Only tests with a class average count, for the gaps and the charts. Biology has "
                               "none in the sheet, but it is part of Avg %.", muted), PageBreak()]
    for k, name in enumerate(names):
        g = d[d.Name == name]
        s = D.summary(g, "Name", zero)
        if s.empty:
            el += [P(name, h1), P("No test results for this selection."), PageBreak()]
            continue
        s = s.iloc[0]
        el += [P(f"{name}: {title}" if title else name, h1), P(f"{g.Course.iloc[0]}. {scope.removeprefix('All courses; ')}. Tests from {g.Date.min():%d %b %Y} to "
                              f"{g.Date.max():%d %b %Y}. Created {date.today():%d %b %Y}.", muted), Spacer(1, 6)]
        tiles = [("Average rank", _fmt(s["Average rank"])), ("Best rank", _fmt(s["Best rank"], "0")),
                 ("Top-10 ranks", f"{s['Top-10 ranks']} of {s['Ranks counted']}"),
                 ("Average marks", _fmt(s["Average %"]) + "%"),
                 ("Gap to class avg*", _fmt(s["Gap to class avg"], "+")),
                 ("Tests taken", f"{s['Tests taken']} of {s['Tests held']}")]
        big = ParagraphStyle("big", parent=body, fontSize=14, leading=18, fontName="Helvetica-Bold")
        tt = Table([[P(a, muted) for a, _ in tiles], [P(b, big) for _, b in tiles]], colWidths=[W / 6] * 6)
        tt.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f4f6f9")),
                                ("BOTTOMPADDING", (0, 1), (-1, 1), 7)]))
        el += [tt, P("Key points", h2)] + [Paragraph("&bull; " + escape(o), body)
                                           for o in D.observations(d, name, zero)]
        sub = D.summary(g, "Subject", zero)
        el += [P("Subjects", h2), stats(sub, "Subject", "Subject")]
        comp = sub[sub["Class avg %"].notna()]
        if len(comp):
            el += [Spacer(1, 5), _bars(comp, "Subject", W)]
        mo = D.summary(g, "Month", zero)
        mr = mo[mo["Average rank"].notna()]
        mc = mo[mo["Class avg %"].notna()]
        el += [P("Month by month", h2), stats(mo, "Month", "Month")]
        if len(mr) > 1:
            el += [KeepTogether([Spacer(1, 5), P("Average rank each month. Higher on the chart is better.", muted),
                                 _rank_months(mr, W)])]
        if len(mc) > 1:
            el += [KeepTogether([Spacer(1, 5), P("Average marks, for tests with a class average", muted), _months(mc, W)])]
        ch = D.summary(g, ["Subject", "Chapter"], zero).sort_values(["Subject", "Average rank"], ascending=[True, False])
        ch["Label"] = ch.Subject + ": " + ch.Chapter
        el += [P("Chapters, weakest rank first in each subject", h2), stats(ch, "Label", "Chapter", 42)]
        ex = D.summary(g, "Exam_Type", zero)
        if len(ex) > 1:
            el += [P("DCT and Weekly tests", h2), stats(ex, "Exam_Type", "Exam type")]
        el += [Spacer(1, 6), P("* Only tests with a class average count. Biology has none in the sheet.", muted)]
        if log:
            rows = [[f"{r.Date:%d %b %y}", P(r.Subject, small), P(r.Chapter, small), r.Exam_Type,
                     _fmt(r.Rank, "0") + ("+" if r.RankType == "Combined" else ""),
                     f"{r.Marks:g}/{r.Total:g}" if r.Status == "Present" else r.Status,
                     _fmt(r.Pct) if r.Status == "Present" else "-", _fmt(r.ClassAvgPct), _fmt(r.HighestPct)] for r in g.sort_values("Date").itertuples()]
            el += [P("All tests", h2), table(["Date", "Subject", "Chapter", "Type", "Rank", "Marks", "Student %",
                                              "Class avg %", "Highest %"],
                                             rows, [11, 12, 33, 9, 7, 13, 10, 10, 10], left=4),
                   P("+ One combined rank for that day's whole paper.", muted)]
        if k < len(names) - 1:
            el += [PageBreak()]
    el += [P("How the figures are worked out", h2)] + [P(n, muted) for n in NOTES]

    def foot(c, doc):
        c.setFont("Helvetica", 7.5)
        c.setFillColor(colors.HexColor(MUTED))
        c.drawRightString(A4[0] - 16 * mm, 9 * mm, f"Page {doc.page}")

    SimpleDocTemplate(buf, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=14 * mm,
                      bottomMargin=15 * mm, title="Student performance report").build(el, onFirstPage=foot,
                                                                                      onLaterPages=foot)
    return buf.getvalue()
