import io
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import data as D
import report as R

SHEET = Path(__file__).parent / "data" / "class11_data.csv"
SLOTS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
BLUE, ORANGE, AQUA = SLOTS[:3]
RAMP = ["#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"]
INK, MUTED, GRID = "#191919", "#666666", "#e7e7e7"

st.set_page_config("Student performance", "📊", layout="wide")


@st.cache_data(show_spinner="Reading the sheet...")
def load(raw):
    return D.clean(pd.read_csv(io.BytesIO(raw), encoding="utf-8-sig"))


def style(fig, height=340, pct="y"):
    fig.update_layout(height=height, margin=dict(l=8, r=8, t=36, b=8), plot_bgcolor="white", paper_bgcolor="white",
                      font=dict(color=MUTED, size=12), hoverlabel=dict(bgcolor="white", font_color=INK),
                      legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0, title=None), bargap=.35,
                      bargroupgap=.08, barcornerradius=4)
    fig.update_xaxes(showgrid=False, linecolor="#c2c2c2", title=None)
    fig.update_yaxes(gridcolor=GRID, zeroline=False, title=None)
    if pct:
        getattr(fig, f"update_{pct}axes")(range=[0, 108], ticksuffix="%", tickvals=[0, 25, 50, 75, 100],
                                         showgrid=True, gridcolor=GRID)
    return fig


def show(fig, key):
    st.plotly_chart(fig, width="stretch", key=key, config={"displaylogo": False})


def table(t, key=None, height=None):
    cfg = {}
    for c in t.columns:
        if pd.api.types.is_datetime64_any_dtype(t[c]):
            cfg[c] = st.column_config.DateColumn(format="MMM YYYY" if c == "Month" else "DD MMM YYYY")
        elif c in ("Average %", "Student %"):
            cfg[c] = st.column_config.ProgressColumn(format="%.1f", min_value=0, max_value=100)
        elif c in ("Gap to class avg", "Change", "Change vs class", "Places gained"):
            cfg[c] = st.column_config.NumberColumn(format="%+.1f")
        elif pd.api.types.is_float_dtype(t[c]):
            cfg[c] = st.column_config.NumberColumn(format="%.0f" if c in ("Median rank", "Best rank", "Worst rank", "Rank") else "%.1f")
    st.dataframe(t, hide_index=True, width="stretch", column_config=cfg, key=key,
                 **({"height": height} if height else {}))


def versus(t, label):
    """Student, class average and class highest, side by side."""
    fig = go.Figure()
    for col, name, c in (("Student avg % (compared)", "Student", BLUE), ("Class avg %", "Class average", ORANGE),
                         ("Class highest %", "Class highest", AQUA)):
        fig.add_bar(x=t[label], y=t[col], name=name, marker_color=c, text=t[col].map("{:.0f}".format),
                    textposition="outside", textfont_color=INK, cliponaxis=False,
                    hovertemplate="%{x}<br>" + name + ": %{y:.1f}%<extra></extra>")
    return style(fig)


def rank_axis(fig, height=340):
    """Rank charts: 1 at the top."""
    style(fig, height, None).update_yaxes(autorange="reversed", rangemode="normal", title="Rank (1 is best)")
    return fig


def num(v, f="{:.1f}"):
    return "n/a" if pd.isna(v) else f.format(v)


# ---------------------------------------------------------------- data source
with st.sidebar:
    st.header("Data")
    up = st.file_uploader("Use an updated sheet (CSV)", type="csv",
                          help="Same columns as the 11th class data sheet. Nothing leaves this computer.")
    st.header("Options")
    zero = st.toggle("Count absences as 0%", help="Off: tests with zero marks are left out of averages.")
try:
    full, issues = load(up.getvalue() if up else SHEET.read_bytes())
except Exception as e:
    st.error(f"This sheet could not be read. {e}")
    st.stop()
with st.sidebar:
    n_sus = int(full.Suspect.sum())
    skip = st.toggle(f"Leave out {n_sus} possible copied results", disabled=not n_sus,
                     help="Results that match a classmate's rank and marks for several tests in a row. "
                          "See the Data checks tab.")
colour = {n: SLOTS[i] if i < len(SLOTS) else "#9c9c9c" for i, n in enumerate(sorted(full.Name.unique()))}

st.title("Student performance")

# -------------------------------------------------------------------- filters
c = st.columns([1, 1.9, 1.9, 1, 2.1])
course = c[0].selectbox("Course", ["All", *sorted(full.Course.unique())])
pool = full if course == "All" else full[full.Course == course]
who = c[1].multiselect("Students", sorted(pool.Name.unique()), placeholder="All students")
subs = c[2].multiselect("Subjects", [s for s in D.SUBJECTS if s in set(pool.Subject)], placeholder="All subjects")
kind = c[3].selectbox("Exam type", ["All", *sorted(full.Exam_Type.unique())])
lo, hi = full.Date.min().date(), full.Date.max().date()
span = c[4].date_input("Dates", (lo, hi), min_value=lo, max_value=hi, format="DD/MM/YYYY")
if len(span) != 2:
    st.info("Pick an end date to continue.")
    st.stop()

d = pool[pool.Date.dt.date.between(*span)]
if who:
    d = d[d.Name.isin(who)]
if subs:
    d = d[d.Subject.isin(subs)]
if subs:  # a combined rank says nothing about one subject
    d = d.assign(RankOverall=d.RankSubject)
if skip:
    d = d[~d.Suspect]
any_kind = d  # before the exam type filter, for the separate PDFs
if kind != "All":
    d = d[d.Exam_Type == kind]
if D.scored(d, zero).empty:
    st.warning("No test results match these filters.")
    st.stop()
names = sorted(D.scored(d, zero).Name.unique())


def scope_for(k):
    return "; ".join([f"{'All courses' if course == 'All' else course}", ", ".join(subs) or "all subjects",
                       "DCT and Weekly tests" if k == "All" else f"{k} tests",
                       f"{span[0]:%d %b %Y} to {span[1]:%d %b %Y}"]
                      + (["absences counted as 0%"] if zero else []) + (["possible copied results left out"] if skip else []))


scope = scope_for(kind)

tabs = st.tabs(["Overview", "Student report", "Chapters", "Class comparison", "All tests", "Data checks", "Downloads"])
S = D.summary(d, ["Name", "Course"], zero).sort_values(["Course", "Average rank"])

# ------------------------------------------------------------------- overview
with tabs[0]:
    if S.Course.nunique() > 1:
        st.caption("NEET and JEE students sit different papers, and only NEET has Biology. "
                   "Compare students within a course.")
    for crs, t in S.groupby("Course"):
        st.subheader(f"{crs} students")
        for col, r in zip(st.columns(max(len(t), 3)), t.to_dict("records")):
            with col.container(border=True):
                st.metric(r["Name"], num(r["Average rank"]), help="Average rank. 1 is best.")
                st.caption(f"Average rank. Ranked 1st {r['Times ranked 1st']} times, top 10 in "
                           f"{r['Top-10 ranks']} of {r['Ranks counted']}.")
                st.caption(f"Marks {r['Average %']:.1f}%, {num(r['Gap to class avg'], '{:+.1f}')} against class "
                           f"average. {r['Tests taken']} of {r['Tests held']} tests taken.")
    if "Biology" in set(d.Subject):
        st.caption("The gap to class average leaves out Biology, which has no class average in the sheet.")

    see = st.segmented_control("Charts show", ["Rank", "Marks"], default="Rank", required=True, key="see")
    by_rank = see == "Rank"
    a, b = st.columns([1, 1.25])
    with a:
        st.subheader("Average rank by subject" if by_rank else "Average marks by subject")
        m = D.subject_matrix(d, zero, "RankSubject" if by_rank else "Pct").loc[lambda x: [n for n in S.Name if n in x.index]]
        fig = go.Figure(go.Heatmap(z=m.values, x=list(m.columns), y=list(m.index), zmin=1 if by_rank else 20,
                                   zmax=max(30, m.max().max()) if by_rank else 100, reversescale=by_rank, xgap=2, ygap=2,
                                   colorscale=[[i / 4, h] for i, h in enumerate(RAMP)], showscale=False,
                                   hovertemplate="%{y}<br>%{x}: %{z:.1f}" + ("" if by_rank else "%") + "<extra></extra>"))
        for y in m.index:
            for x in m.columns:
                v = m.at[y, x]
                fig.add_annotation(x=x, y=y, text="n/a" if pd.isna(v) else f"{v:.1f}" if by_rank else f"{v:.0f}%", showarrow=False,
                                   font=dict(color="white" if (v <= 15 if by_rank else v >= 58) else INK, size=14))
        style(fig, max(240, 62 * len(m) + 50), None).update_yaxes(autorange="reversed", showgrid=False)
        show(fig, "heat")
    with b:
        st.subheader("Average rank by month" if by_rank else "Average marks by month")
        mo = D.summary(d, ["Name", "Month"], zero)
        if len(names) > len(SLOTS):
            st.info(f"Choose up to {len(SLOTS)} students above to see their monthly lines.")
        else:
            fig = go.Figure()
            for n in names:
                g = mo[mo.Name == n]
                fig.add_scatter(x=g.Month, y=g["Average rank" if by_rank else "Average %"], name=n, mode="lines+markers",
                                line=dict(color=colour[n], width=2), marker=dict(size=8),
                                hovertemplate="%{y:.1f}" + ("" if by_rank else "%"))
            (rank_axis if by_rank else style)(fig, 360).update_layout(hovermode="x unified")
            fig.update_xaxes(tickformat="%b %Y", dtick="M1", hoverformat="%b %Y")
            show(fig, "months")
    st.subheader("All statistics")
    table(S, "sum")
    st.subheader("Recent trend")
    st.caption("Latest 10 tests in each subject against the 10 before. 'Places gained' above zero means a better rank. 'Change vs class' allows for harder "
               "or easier papers, by comparing the gap to class average.")
    table(D.trend(d, absent_as_zero=zero), "trend")

# -------------------------------------------------------------- student report
with tabs[1]:
    one = st.selectbox("Student", names, key="one")
    g = d[d.Name == one]
    s = D.summary(g, "Name", zero).iloc[0]
    k = st.columns(6)
    k[0].metric("Average rank", num(s["Average rank"]), help=f"Median rank {num(s['Median rank'], '{:.0f}')}")
    k[1].metric("Times ranked 1st", s["Times ranked 1st"])
    k[2].metric("Top-10 ranks", s["Top-10 ranks"], help=f"Out of {s['Ranks counted']} ranks")
    k[3].metric("Average marks", f"{s['Average %']:.1f}%")
    k[4].metric("Gap to class average", num(s["Gap to class avg"], "{:+.1f}"),
                help=f"Tests with a class average only. Gap to class highest: {num(s['Gap to highest'])}")
    k[5].metric("Tests taken", s["Tests taken"], help=f"Out of {s['Tests held']} held")
    with st.container(border=True):
        st.markdown("**Key points**\n" + "\n".join(f"- {o}" for o in D.observations(d, one, zero)))
    a, b = st.columns(2)
    sub = D.summary(g, "Subject", zero).sort_values("Average rank")
    mo = D.summary(g, ["Subject", "Month"], zero)

    def by_month(col, unit):
        fig = go.Figure()
        for x in mo.Subject.unique():
            q = mo[(mo.Subject == x) & mo[col].notna()]
            i = D.SUBJECTS.index(x) if x in D.SUBJECTS else 7
            fig.add_scatter(x=q.Month, y=q[col], name=x, mode="lines+markers", line=dict(color=SLOTS[i], width=2),
                            marker=dict(size=8), hovertemplate="%{y:.1f}" + unit)
        (style if unit else rank_axis)(fig).update_layout(hovermode="x unified")
        return fig.update_xaxes(tickformat="%b %Y", dtick="M1", hoverformat="%b %Y")

    with a:
        st.subheader("Average rank by subject and month")
        show(by_month("Average rank", ""), "stu_rank")
    with b:
        st.subheader("Rank in every test")
        q = g[g.RankOverall.notna()]
        lab = q.Subject.where(q.RankType != "Combined", "Combined paper") + ", " + q.Exam_Type
        fig = go.Figure(go.Scatter(x=q.Date, y=q.RankOverall, mode="markers", text=lab, customdata=q.Pct,
                                   marker=dict(size=9, color=BLUE, line=dict(color="white", width=1.5)),
                                   hovertemplate="%{x|%d %b %Y}<br>%{text}<br>Rank %{y:.0f}<br>"
                                                 "Marks %{customdata:.1f}%<extra></extra>"))
        show(rank_axis(fig).update_xaxes(tickformat="%b %Y", dtick="M1"), "stu_dots")
    a, b = st.columns(2)
    with a:
        st.subheader("Marks against the class")
        t = sub[sub["Class avg %"].notna()]
        if len(t):
            show(versus(t, "Subject"), "stu_vs")
        else:
            st.info("The sheet has no class average for these tests.")
    with b:
        st.subheader("Average marks by subject and month")
        show(by_month("Average %", "%"), "stu_mo")
    st.subheader("Subjects")
    table(sub, "stu_sub")
    st.subheader("DCT and Weekly tests")
    table(D.summary(g, "Exam_Type", zero).rename(columns={"Exam_Type": "Exam type"}), "stu_ex")
    st.download_button(f"Download {one}'s report (PDF)", lambda: R.pdf(d, [one], scope, zero),
                       f"{one.replace(' ', '_')}_report.pdf", "application/pdf", key="dl_one", type="primary",
                       on_click="ignore")

# -------------------------------------------------------------------- chapters
with tabs[2]:
    a, b = st.columns(2)
    one = a.selectbox("Student", names, key="ch_who")
    g = d[d.Name == one]
    sb = b.selectbox("Subject", [x for x in D.SUBJECTS if x in set(D.scored(g, zero).Subject)], key="ch_sub")
    t = D.summary(g[g.Subject == sb], "Chapter", zero).sort_values("Average rank", ascending=False)
    r = t[t["Average rank"].notna()]
    st.subheader("Average rank")
    if len(r):
        fig = go.Figure(go.Bar(x=r["Average rank"], y=r.Chapter, orientation="h", marker_color=BLUE,
                               text=r["Average rank"].map("{:.1f}".format), textposition="outside",
                               textfont_color=INK, cliponaxis=False, customdata=r[["Best rank", "Ranks counted"]],
                               hovertemplate="%{y}<br>Average rank %{x:.1f}<br>Best rank %{customdata[0]:.0f}"
                                             "<br>Ranks: %{customdata[1]}<extra></extra>"))
        style(fig, 34 * len(r) + 70, None).update_yaxes(autorange="reversed", showgrid=False)
        show(fig, "chap_rank")
    else:
        st.info("These tests only have a combined rank, not a rank for this subject.")
    st.caption("Weakest rank first. A shorter bar is a better rank.")
    st.subheader("Average marks")
    fig = go.Figure(go.Bar(x=t["Average %"], y=t.Chapter, orientation="h", marker_color=BLUE, name="Student average",
                           text=t["Average %"].map("{:.0f}%".format), textposition="inside",
                           insidetextanchor="start", textfont_color="white", customdata=t["Tests taken"],
                           hovertemplate="%{y}<br>Student: %{x:.1f}%<br>Tests: %{customdata}<extra></extra>"))
    if t["Class avg %"].notna().any():
        fig.add_scatter(x=t["Class avg %"], y=t.Chapter, mode="markers", name="Class average",
                        marker=dict(color=ORANGE, size=11, line=dict(color="white", width=2)),
                        hovertemplate="%{y}<br>Class average: %{x:.1f}%<extra></extra>")
    style(fig, 34 * len(t) + 90, "x").update_yaxes(autorange="reversed", showgrid=False)
    fig.update_layout(showlegend=True)
    show(fig, "chap")
    st.caption("Same order as above. Chapters with one or two tests can move a lot on a single result. "
               "Spelling variants of a chapter are grouped together.")
    table(t, "chap_t")

# ------------------------------------------------------------ class comparison
with tabs[3]:
    cmp = d[(d.Status == "Present") & d.ClassAvgPct.notna()]
    if cmp.empty:
        st.info("The sheet has no class average for these tests. Biology, for example, has none.")
    else:
        st.caption("Uses only tests that have a class average, so Biology is not included.")
        for crs, t in S[S["Class avg %"].notna()].groupby("Course"):
            st.subheader(f"{crs}: student, class average and class highest")
            show(versus(t, "Name"), f"vs_{crs}")
        st.subheader("Gap to class average, test by test")
        a, b = st.columns(2)
        one = a.selectbox("Student", sorted(cmp.Name.unique()), key="cmp_who")
        g = cmp[cmp.Name == one]
        sb = b.selectbox("Subject", [x for x in D.SUBJECTS if x in set(g.Subject)], key="cmp_sub")
        g = g[g.Subject == sb].reset_index(drop=True)
        fig = go.Figure()
        for mask, name, col in ((g.VsAvg >= 0, "Above class average", BLUE), (g.VsAvg < 0, "Below class average", "#ec4647")):
            q = g[mask]
            fig.add_bar(x=q.index + 1, y=q.VsAvg, name=name, marker_color=col,
                        customdata=q.assign(D=q.Date.dt.strftime("%d %b %Y"))[["D", "Chapter", "Pct", "ClassAvgPct", "HighestPct"]],
                        hovertemplate="%{customdata[0]}, %{customdata[1]}<br>Student %{customdata[2]:.1f}%<br>"
                                      "Class average %{customdata[3]:.1f}%<br>Highest %{customdata[4]:.1f}%"
                                      "<br>Gap %{y:+.1f}<extra></extra>")
        style(fig, 320, None).update_yaxes(zeroline=True, zerolinecolor="#c2c2c2", title="Points")
        fig.update_xaxes(title="Test number, oldest to newest")
        show(fig, "gap")
        st.subheader("By student and subject")
        t = D.summary(cmp, ["Name", "Subject"], zero)
        table(t[["Name", "Subject", "Average rank", "Median rank", "Best rank", "Top-10 ranks", "Compared tests", "Student avg % (compared)", "Class avg %", "Gap to class avg",
                 "Above class avg (% of tests)", "Class highest %", "Gap to highest"]], "cmp_t")

# ------------------------------------------------------------------- all tests
with tabs[4]:
    q = st.text_input("Search topic or chapter")
    t = R.test_table(d).sort_values("Date", ascending=False)
    if q:
        t = t[t.Chapter.str.contains(q, case=False, regex=False)
              | t["Topic (as entered)"].str.contains(q, case=False, regex=False)]
    st.caption(f"{len(t)} results")
    table(t, "tests", 560)

# ----------------------------------------------------------------- data checks
with tabs[5]:
    if n_sus:
        w = full[full.Suspect]
        st.warning(f"{n_sus} results for {', '.join(w.Name.unique())} ({w.Date.min():%d %b} to {w.Date.max():%d %b %Y}) "
                   "have the same rank and marks as a classmate's. They are still counted. Check them against the "
                   "original records, or leave them out with the switch in the sidebar.")
    st.markdown("\n".join(f"- {n}" for n in R.NOTES))
    st.subheader(f"{len(issues)} entries fixed or flagged")
    st.caption("'SheetRow' is the row number in the CSV. The original file is never changed.")
    table(issues, "issues", 560)

# ------------------------------------------------------------------- downloads
with tabs[6]:
    with st.container(border=True):
        st.markdown("**Clean sheet**")
        st.write("Your whole sheet with the errors fixed and repeats removed, in the same columns, plus the chapter "
                 "and paper total. It ignores the filters above. The Excel file also lists every change.")
        x, y, _ = st.columns([1.2, 1.2, 3])
        x.download_button("Download clean sheet (Excel)", lambda: R.clean_excel(full, issues), "clean_sheet.xlsx",
                          "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", type="primary",
                          key="dl_cx", on_click="ignore", width="stretch")
        y.download_button("Download clean sheet (CSV)",
                          lambda: R.clean_sheet(full).to_csv(index=False).encode("utf-8-sig"), "clean_sheet.csv",
                          "text/csv", key="dl_cc", on_click="ignore", width="stretch")
    st.subheader("PDF for each student")
    st.caption("Follows the filters above, except exam type: each file here covers either all tests or Weekly tests only.")
    sets = [("All tests", any_kind, scope_for("All")),
            ("Weekly tests", any_kind[any_kind.Exam_Type == "Weekly"], scope_for("Weekly"))]
    for n in sorted(D.scored(any_kind, zero).Name.unique()):
        row = st.columns([1.4, 1.2, 1.2, 1.6], vertical_alignment="center")
        row[0].write(n)
        for col, (label, part, sc) in zip(row[1:], sets):
            count = int((part[part.Name == n].Status == "Present").sum())
            col.download_button(f"{label} ({count})",
                                lambda n=n, label=label, part=part, sc=sc: R.pdf(part, [n], sc, zero, title=label),
                                f"{n.replace(' ', '_')}_{label.replace(' ', '_')}.pdf", "application/pdf",
                                key=f"pdf_{label}_{n}", on_click="ignore", width="stretch", disabled=not count)
    st.download_button("Download all of these (ZIP)", lambda: R.pdf_zip(sets, zero), "student_pdfs.zip",
                       "application/zip", type="primary", key="dl_zip", on_click="ignore")
    st.subheader("Reports")
    st.caption(f"Reports follow the filters above. Now: {scope}; {len(names)} students.")
    a, b, c3 = st.columns(3)
    with a.container(border=True):
        st.markdown("**Full analysis (Excel)**")
        st.write("Student, subject, chapter, month and exam type statistics, trends, every test, and data checks.")
        st.download_button("Download Excel", lambda: R.excel(d, issues, scope, zero), "student_analysis.xlsx",
                           "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", type="primary",
                           key="dl_x", on_click="ignore")
    with b.container(border=True):
        st.markdown("**Combined report (PDF)**")
        st.write("A summary page, then every student, in one file.")
        log = st.checkbox("Include the list of every test", True)
        st.download_button("Download PDF", lambda: R.pdf(d, names, scope, zero, log),
                           "all_students_report.pdf", "application/pdf", type="primary", key="dl_p",
                           on_click="ignore")
    with c3.container(border=True):
        st.markdown("**Filtered test results (CSV)**")
        st.write("One row per student per test for the current filters, with gaps to class average and highest.")
        st.download_button("Download CSV", R.test_table(d).to_csv(index=False).encode("utf-8-sig"),
                           "test_results.csv", "text/csv", type="primary", key="dl_c", on_click="ignore")
