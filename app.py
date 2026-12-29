import io
import sys
from html import escape
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import auth
import data as D
import report as R

SHEET = Path(__file__).parent / "data" / "class11_data.csv"
SLOTS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
BLUE, ORANGE, AQUA = SLOTS[:3]
RAMP = ["#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"]
INK, MUTED, GRID = "#191919", "#666666", "#e7e7e7"

st.set_page_config("Student performance", "📊", layout="wide")
st.html("""<style>
[data-testid="stMainBlockContainer"] {padding-top: 2.2rem; padding-bottom: 3rem; max-width: 1360px}
[data-testid="stMain"] h3 {font-size: 1.12rem; font-weight: 650; padding: .6rem 0 .2rem}
[data-testid="stPlotlyChart"] {background: #fff; border: 1px solid #e1e5ea; border-radius: 12px; overflow: hidden}
[data-testid="stMetric"] {background: #fff; border: 1px solid #e1e5ea; border-radius: 12px; padding: 12px 16px}
[data-testid="stMetricValue"] {font-size: 1.7rem; font-weight: 650}
[class*="st-key-card_"] {background: #fff}
.hd {background: #0e3d7e; border-radius: 14px; padding: 20px 26px; color: #fff}
.hd b {font-size: 1.6rem; font-weight: 700; display: block; line-height: 1.3}
.hd span {color: #cce3fd; font-size: .95rem}
.cards {display: grid; grid-template-columns: repeat(auto-fill, minmax(290px, 1fr)); gap: 16px}
.cd {background: #fff; border: 1px solid #e1e5ea; border-radius: 14px; padding: 18px 20px; color: #191919}
.cd .top {display: flex; justify-content: space-between; align-items: flex-start}
.cd .nm {font-weight: 650; font-size: 1.08rem}
.cd .mu {color: #666; font-size: .82rem}
.cd .rk {text-align: right; line-height: 1.1}
.cd .rk b {font-size: 2.1rem; font-weight: 700; color: #1757ac; display: block}
.cd .bar {height: 7px; border-radius: 4px; background: #e4ecf6; margin: 6px 0 14px; overflow: hidden}
.cd .bar i {display: block; height: 100%; background: #257de0; border-radius: 4px}
.cd .row {display: grid; grid-template-columns: repeat(3, 1fr); border-top: 1px solid #e7e7e7; padding-top: 12px}
.cd .row b {display: block; font-size: 1.12rem; font-weight: 650}
</style>""")


@st.cache_data(show_spinner="Reading the sheet...")
def load(raw):
    return D.clean(pd.read_csv(io.BytesIO(raw), encoding="utf-8-sig"))


def style(fig, height=340, pct="y"):
    fig.update_layout(height=height, margin=dict(l=16, r=20, t=44, b=16), plot_bgcolor="white", paper_bgcolor="white",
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


WEB = sys.platform == "emscripten"  # running inside the visitor's browser (GitHub Pages)


def download(where, label, make, name, mime, key, **kw):
    """Build the file when asked for. In the browser version that takes two clicks: prepare, then save."""
    if not WEB:
        where.download_button(label, make, name, mime, key=key, on_click="ignore", **kw)
        return
    slot, store = where.empty(), "file_" + key
    now = (admin, scope, tuple(names), up.file_id if up else None, st.session_state.get("log", True))
    ready = st.session_state.get(store)
    if not (ready and ready[0] == now) and slot.button(label, key=key + "_make", **kw):
        slot.button("Preparing...", key=key + "_wait", disabled=True)
        ready = st.session_state[store] = (now, make())
    if ready and ready[0] == now:
        slot.download_button("Save file", ready[1], name, mime, key=key + "_save", on_click="ignore",
                             icon=":material/download:", **{**kw, "type": "primary"})


MAIN = ["Name", "Course", "Subject", "Chapter", "Exam type", "Tests taken", "Average rank", "Best rank", "Times ranked 1st",
        "Top-10 ranks", "Average %", "Class avg %", "Gap to class avg", "Class highest %", "Gap to highest"]


def stats_table(t, key):
    """The main columns, with every statistic one click away."""
    table(t[[c for c in MAIN if c in t.columns]], key)
    with st.expander("Show every statistic"):
        table(t, key + "_all")


def student_card(r):
    share = r["Top-10 (% of ranks)"]
    share = 0 if pd.isna(share) else share
    return f"""<div class="cd"><div class="top"><div><div class="nm">{escape(r['Name'])}</div>
      <div class="mu">{escape(r['Course'])}, {r['Tests taken']} of {r['Tests held']} tests taken</div></div>
      <div class="rk"><b>{num(r['Average rank'])}</b><span class="mu">average rank</span></div></div>
      <div class="mu" style="margin-top:12px">Top 10 in {r['Top-10 ranks']} of {r['Ranks counted']} ranked tests</div>
      <div class="bar"><i style="width:{share:.0f}%"></i></div>
      <div class="row"><div><b>{r['Times ranked 1st']}</b><span class="mu">times 1st</span></div>
      <div><b>{r['Average %']:.1f}%</b><span class="mu">average marks</span></div>
      <div><b>{num(r['Gap to class avg'], '{:+.1f}')}</b><span class="mu">vs class avg</span></div></div></div>"""


def num(v, f="{:.1f}"):
    return "n/a" if pd.isna(v) else f.format(v)


# ---------------------------------------------------------------- data source
admin = st.session_state.get("admin", False)
up = None
with st.sidebar:
    if admin:
        st.markdown(":material/verified_user: Logged in as **admin**")
        if st.button("Log out", icon=":material/logout:", width="stretch"):
            st.session_state.clear()
            st.rerun()
    else:
        with st.form("login", border=False):
            st.header("Admin login")
            user = st.text_input("Username")
            word = st.text_input("Password", type="password")
            if st.form_submit_button("Log in", width="stretch"):
                if auth.check(user, word):
                    st.session_state["admin"] = True
                    st.rerun()
                st.error("Wrong username or password.")
if not admin:  # view only: no table export or chart image buttons
    st.html('<style>[data-testid="stElementToolbar"], .modebar {display: none !important}</style>')
with st.sidebar:
    if admin:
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
n_sus = int(full.Suspect.sum())
skip = admin and st.sidebar.toggle(f"Leave out {n_sus} possible copied results", disabled=not n_sus,
                                   help="Results that match a classmate's rank and marks for several tests in a row. "
                                        "See the Data checks tab.")
if not admin:  # the "possible copy" flag is for staff to check, not for students
    full = full.assign(Suspect=False)
colour = {n: SLOTS[i] if i < len(SLOTS) else "#9c9c9c" for i, n in enumerate(sorted(full.Name.unique()))}

st.html(f"""<div class="hd"><b>Student performance</b><span>{full.Name.nunique()} students, {full.TestID.nunique()} tests,
{full.Date.min():%d %b %Y} to {full.Date.max():%d %b %Y}. Ordered by rank, where 1 is best.</span></div>""")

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

tabs = st.tabs([":material/dashboard: Overview", ":material/person: Student report", ":material/menu_book: Chapters",
                ":material/groups: Class comparison", ":material/list: All tests",
                ":material/download: Downloads",
                *([":material/fact_check: Data checks"] if admin else [])])
S = D.summary(d, ["Name", "Course"], zero).sort_values(["Course", "Average rank"])

# ------------------------------------------------------------------- overview
with tabs[0]:
    if S.Course.nunique() > 1:
        st.caption("NEET and JEE students sit different papers, and only NEET has Biology. "
                   "Compare students within a course.")
    for crs, t in S.groupby("Course"):
        st.subheader(f"{crs} students")
        st.html('<div class="cards">' + "".join(map(student_card, t.to_dict("records"))) + "</div>")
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
    st.subheader("Summary table")
    stats_table(S, "sum")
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
    k[4].metric("Vs class avg", num(s["Gap to class avg"], "{:+.1f}"),
                help=f"Tests with a class average only. Gap to class highest: {num(s['Gap to highest'])}")
    k[5].metric("Tests taken", s["Tests taken"], help=f"Out of {s['Tests held']} held")
    with st.container(border=True, key="card_key"):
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
    stats_table(sub, "stu_sub")
    st.subheader("DCT and Weekly tests")
    stats_table(D.summary(g, "Exam_Type", zero).rename(columns={"Exam_Type": "Exam type"}), "stu_ex")
    download(st, f"Download {one}'s report (PDF)", lambda: R.pdf(d, [one], scope, zero),
                       f"{one.replace(' ', '_')}_report.pdf", "application/pdf", key="dl_one", type="primary")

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
    stats_table(t, "chap_t")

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
    if not admin:
        t = t.drop(columns="Possible copy")
    if q:
        t = t[t.Chapter.str.contains(q, case=False, regex=False)
              | t["Topic (as entered)"].str.contains(q, case=False, regex=False)]
    st.caption(f"{len(t)} results")
    table(t, "tests", 560)

# ------------------------------------------------------------------- downloads
with tabs[5]:
    if WEB:
        st.caption("Click a file to prepare it, which can take a few seconds. Then click Save file.")
    if admin:
        with st.container(border=True, key="card_clean"):
            st.markdown("**Clean sheet**")
            st.write("Your whole sheet with the errors fixed and repeats removed, in the same columns, plus the chapter "
                     "and paper total. It ignores the filters above. The Excel file also lists every change.")
            x, y, _ = st.columns([1.2, 1.2, 3])
            download(x, "Download clean sheet (Excel)", lambda: R.clean_excel(full, issues), "clean_sheet.xlsx",
                              "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", type="primary",
                              key="dl_cx", width="stretch")
            download(y, "Download clean sheet (CSV)",
                              lambda: R.clean_sheet(full).to_csv(index=False).encode("utf-8-sig"), "clean_sheet.csv",
                              "text/csv", key="dl_cc", width="stretch")
    st.subheader("PDF for each student")
    st.caption("Follows the filters above, except exam type: each file here covers either all tests or Weekly tests only.")
    sets = [("All tests", any_kind, scope_for("All")),
            ("Weekly tests", any_kind[any_kind.Exam_Type == "Weekly"], scope_for("Weekly"))]
    for n in sorted(D.scored(any_kind, zero).Name.unique()):
        row = st.columns([1.4, 1.2, 1.2, 1.6], vertical_alignment="center")
        row[0].write(n)
        for col, (label, part, sc) in zip(row[1:], sets):
            count = int((part[part.Name == n].Status == "Present").sum())
            download(col, f"{label} ({count})",
                                lambda n=n, label=label, part=part, sc=sc: R.pdf(part, [n], sc, zero, title=label),
                                f"{n.replace(' ', '_')}_{label.replace(' ', '_')}.pdf", "application/pdf",
                                key=f"pdf_{label}_{n}", width="stretch", disabled=not count)
    download(st, "Download all of these (ZIP)", lambda: R.pdf_zip(sets, zero), "student_pdfs.zip",
                       "application/zip", type="primary", key="dl_zip")
    st.subheader("Reports")
    st.caption(f"Reports follow the filters above. Now: {scope}; {len(names)} students.")
    a, b, c3 = st.columns(3) if admin else (None, st.columns(2)[0], None)
    if admin:
        with a.container(border=True, key="card_a", height="stretch"):
            st.markdown("**Full analysis (Excel)**")
            st.write("Student, subject, chapter, month and exam type statistics, trends, every test, and data checks.")
            download(st, "Download Excel", lambda: R.excel(d, issues, scope, zero), "student_analysis.xlsx",
                               "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", type="primary",
                               key="dl_x")
    with b.container(border=True, key="card_b", height="stretch"):
        st.markdown("**Combined report (PDF)**")
        st.write("A summary page, then every student, in one file.")
        log = st.checkbox("Include the list of every test", True, key="log")
        download(st, "Download PDF", lambda: R.pdf(d, names, scope, zero, log),
                           "all_students_report.pdf", "application/pdf", type="primary", key="dl_p")
    if admin:
        with c3.container(border=True, key="card_c3", height="stretch"):
            st.markdown("**Filtered test results (CSV)**")
            st.write("One row per student per test for the current filters, with gaps to class average and highest.")
            download(st, "Download CSV", lambda: R.test_table(d).to_csv(index=False).encode("utf-8-sig"),
                               "test_results.csv", "text/csv", type="primary", key="dl_c")

# ----------------------------------------------------------------- data checks
if admin:
    with tabs[6]:
        if n_sus:
            w = full[full.Suspect]
            st.warning(f"{n_sus} results for {', '.join(w.Name.unique())} ({w.Date.min():%d %b} to {w.Date.max():%d %b %Y}) "
                       "have the same rank and marks as a classmate's. They are still counted. Check them against the "
                       "original records, or leave them out with the switch in the sidebar.")
        st.markdown("\n".join(f"- {n}" for n in R.NOTES))
        st.subheader(f"{len(issues)} entries fixed or flagged")
        st.caption("'SheetRow' is the row number in the CSV. The original file is never changed.")
        table(issues, "issues", 560)
