"""Load, clean and analyse the test sheet. No Streamlit in here."""
import re
import numpy as np
import pandas as pd

REQUIRED = ["Name", "Course", "Date", "Subject", "Topic", "Rank", "Percentage",
            "Marks", "Average_Marks", "Highest_Mark", "Exam_Type"]
SUBJECTS = ["Physics", "Chemistry", "Maths", "Biology"]

# (pattern, chapter, subject the chapter belongs to or None if it can be several).
# First match wins, so the more specific patterns come first.
CHAPTERS = [
    (r"combo|all chap|all chep|full portion|9 chapter|^topics$", "Mixed / combined test", None),
    (r"iupac", "IUPAC & Isomerism", "Chemistry"),
    (r"redox", "Redox Reactions", "Chemistry"),
    (r"some basic", "Some Basic Concepts", "Chemistry"),
    (r"equilibrium", "Chemical Equilibrium", "Chemistry"),
    (r"bonding|hybridi", "Chemical Bonding", "Chemistry"),
    (r"structure o[fr] atom", "Structure of Atom", "Chemistry"),
    (r"p[eri]*[io]dic", "Periodic Table", "Chemistry"),
    (r"p-block", "p-Block Elements", "Chemistry"),
    (r"hydrocarbon|alkane", "Hydrocarbons", "Chemistry"),
    (r"organic|\bgoc\b", "General Organic Chemistry", "Chemistry"),
    (r"mathematical tools", "Mathematical Tools & Motion", "Physics"),
    (r"basic math", "Basic Mathematics", None),
    (r"^sets", "Sets", "Maths"),
    (r"quadratic", "Quadratic Equations", "Maths"),
    (r"trigonometr", "Trigonometry", "Maths"),
    (r"sequence", "Sequences & Series", "Maths"),
    (r"permut", "Permutation & Combination", "Maths"),
    (r"binomi", "Binomial Theorem", "Maths"),
    (r"^straight line$", "Straight Line", "Maths"),
    (r"^circle$", "Circle", "Maths"),
    (r"circular", "Circular Motion", "Physics"),
    (r"scalar|vector", "Scalars & Vectors", "Physics"),
    (r"unit dim", "Units, Dimensions & Measurement", "Physics"),
    (r"projec|projact", "Projectile Motion", "Physics"),
    (r"kinematic|motion in one|motion in straight", "Motion in One Dimension", "Physics"),
    (r"laws of motion|friction|\blom", "Laws of Motion", "Physics"),
    (r"work energy|^wep$", "Work, Energy & Power", "Physics"),
    (r"elastic|solids", "Elasticity", "Physics"),
    (r"therm|themo", "Thermal Physics", "Physics"),
    (r"s[ae]micond", "Semiconductors", "Physics"),
    (r"centre of mass", "Centre of Mass", "Physics"),
    (r"cell the unit", "Cell: The Unit of Life", "Biology"),
    (r"cell (cycle|division)", "Cell Cycle & Division", "Biology"),
    (r"structur\w* organi[sz]ation", "Structural Organisation in Animals", "Biology"),
    (r"body fluid", "Body Fluids & Circulation", "Biology"),
    (r"biological class", "Biological Classification", "Biology"),
    (r"animal kingdom", "Animal Kingdom", "Biology"),
    (r"plant kingdom", "Plant Kingdom", "Biology"),
    (r"br\w*thing", "Breathing & Exchange of Gases", "Biology"),
    (r"morphology", "Morphology of Flowering Plants", "Biology"),
    (r"anatomy", "Anatomy of Flowering Plants", "Biology"),
    (r"n\w+al control|nervous", "Neural Control & Coordination", "Biology"),
    (r"living world", "The Living World", "Biology"),
    (r"excret", "Excretory Products", "Biology"),
    (r"photosynth", "Photosynthesis", "Biology"),
]


def chapter_of(topic):
    t = re.sub(r"\s+", " ", topic.lower()).strip()
    for pattern, chapter, subject in CHAPTERS:
        if re.search(pattern, t):
            return chapter, subject
    return topic.strip(), None


def _test_total(g):
    """Paper total for one test, inferred from marks / percentage."""
    ok = g[(g.Marks > 0) & (g.RawPct > 0)]
    if ok.empty:
        return np.nan
    est = ok.Marks / ok.RawPct * 100
    near = est.round()
    # tolerance grows as marks get small, because percentages are rounded
    est = near.where((est - near).abs() <= 0.35, est.round(1))
    counts = est.value_counts()
    best = counts[counts == counts.max()].index
    if len(best) > 1:
        high = g.Highest_Mark.max()
        valid = [t for t in best if t == round(t) and t >= high - .5] or list(best)
        return float(min(valid))
    return float(best[0])


def _rank_fits(d, r, pct):
    """Would this percentage put the student in the right order by rank?"""
    o = d[(d.TestID == r.TestID) & (d.Name != r.Name) & (d.Marks > 0) & (d.Rank > 0)]
    return not (((o.Rank < r.Rank) & (o.Percentage < pct - .1))
                | ((o.Rank > r.Rank) & (o.Percentage > pct + .1))).any()


def _integral(x):
    return abs(x - round(x)) < 0.06


def clean(raw):
    """Return (tests, issues). `tests` has one row per student per test."""
    raw = raw.rename(columns=lambda c: str(c).strip())
    missing = [c for c in REQUIRED if c not in raw.columns]
    if missing:
        raise ValueError("Missing columns: " + ", ".join(missing))
    d = raw[REQUIRED].copy()
    for c in ["Name", "Course", "Date", "Subject", "Topic", "Exam_Type"]:
        d[c] = d[c].astype("string").str.replace(r"\s+", " ", regex=True).str.strip()
    d["SheetRow"] = np.arange(len(d)) + 2
    d = d[d.Name.notna() & (d.Name != "")].copy()
    for c in ["Rank", "Percentage", "Marks", "Average_Marks", "Highest_Mark"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    issues = []

    def log(r, problem, action):
        issues.append(dict(SheetRow=int(r.SheetRow), Name=r.Name, Date=r.Date,
                           Subject=r.Subject, Topic=r.Topic, Problem=problem, Action=action))

    d["Date"] = pd.to_datetime(d.Date.str.strip("- "), format="%d-%m-%Y", errors="coerce")
    for r in d[d.Date.isna() | d.Marks.isna() | d.Percentage.isna()].itertuples():
        log(r, "Date, marks or percentage missing or unreadable", "Row left out")
    d = d[d.Date.notna() & d.Marks.notna() & d.Percentage.notna()].copy()
    d["Subject"] = d.Subject.str.title().replace({"Math": "Maths", "Mathematics": "Maths"})
    d["Course"] = d.Course.str.upper()
    d["RawPct"] = d.Percentage

    # chapter names, and subject labels that contradict the chapter
    d["Chapter"] = ""
    for i, r in zip(d.index, list(d.itertuples())):
        chapter, subject = chapter_of(r.Topic)
        if subject and subject != r.Subject:
            if {subject, r.Subject} == {"Physics", "Chemistry"}:
                d.at[i, "Subject"] = subject
                log(r, f"Labelled {r.Subject}, but the topic is {subject}",
                    f"Counted under {subject}")
            else:
                chapter = "Topic unclear"
                log(r, f"Labelled {r.Subject}, but the topic is {subject}",
                    f"Kept in {r.Subject}, chapter shown as 'Topic unclear'")
        d.at[i, "Chapter"] = chapter

    # Repeated blocks: drop only if every student's repeat equals the original.
    # (Two real tests on the same day and topic have different marks for someone.)
    key = ["Course", "Date", "Subject", "Topic"]
    d["n"] = d.groupby(key + ["Name"]).cumcount()
    same = ["Rank", "Marks", "Percentage", "Average_Marks", "Highest_Mark"]
    drop = []
    for _, g in d.groupby(key):
        for n in range(1, g.n.max() + 1):
            first = g[g.n == 0].set_index("Name")[same]
            rep = g[g.n == n]
            a = first.reindex(rep.Name).fillna(-1).to_numpy()
            if (a == rep[same].fillna(-1).to_numpy()).all():
                drop += list(rep.index)
    for r in d.loc[drop].itertuples():
        log(r, "Exact repeat of an earlier test entry", "Repeat removed")
    d = d.drop(index=drop)
    d["n"] = d.groupby(key + ["Name"]).cumcount()
    d["TestID"] = (d.Course + "|" + d.Date.dt.strftime("%Y-%m-%d") + "|" + d.Subject + "|"
                   + d.Topic + "|" + d.n.astype(str))

    # paper total, then repair rows where marks and percentage disagree
    d["Total"] = d.TestID.astype(object).map(
        {k: _test_total(g) for k, g in d.groupby("TestID")}).astype("float64")
    d["Pct"] = d.Percentage.astype("float64")
    d["Marks"] = d.Marks.astype("float64")
    d["ClassOK"] = True

    # Two tests on one day entered against each other's topic: each row implies
    # the other test's paper total exactly.
    d["Own"] = (d.Marks / d.RawPct.where(d.RawPct > 0) * 100)
    off = d[(d.Own - d.Total).abs() > 1]
    for _, g in off.groupby(["Name", "Date", "Subject"]):
        if len(g) != 2:
            continue
        a, b = g.index
        if abs(d.at[a, "Own"] - d.at[b, "Total"]) < .2 and abs(d.at[b, "Own"] - d.at[a, "Total"]) < .2:
            for x, y in ((a, b), (b, a)):
                log(d.loc[x], "Result implies the paper total of the same day's other test",
                    f"Result swapped with '{d.at[y, 'Topic']}'")
            cols = ["Marks", "Percentage", "Pct", "RawPct", "Rank"]
            d.loc[[a, b], cols] = d.loc[[b, a], cols].to_numpy()
    d = d.drop(columns="Own")

    for i, r in zip(d.index, list(d.itertuples())):
        T, m, p = r.Total, r.Marks, r.Percentage
        if not T or np.isnan(T) or m == 0 or abs(m / T * 100 - p) <= 0.6:
            continue
        new_m, new_p, why = m, p, None
        if m > T and p <= T and _integral(p):
            new_m, new_p, why = p, p / T * 100, "marks and percentage swapped"
        elif m > T:
            own = m / p * 100
            d.at[i, "ClassOK"] = False
            d.at[i, "Total"] = own
            log(r, f"Marks {m:g} are above this test's total of {T:g}",
                f"Percentage kept ({p:g}%); left out of class comparisons")
            continue
        elif r.Rank == 1 and (m == T or p == 100):
            new_m, new_p, why = T, 100.0, "rank 1 with one value at full marks"
        elif m == T and p <= T and _integral(p) and not _rank_fits(d, r, p / T * 100) and _rank_fits(d, r, p):
            new_m, why = p * T / 100, "percentage fits the rank order, marks do not"
        elif m == T and p <= T and _integral(p):
            new_m, new_p, why = p, p / T * 100, "marks and percentage swapped"
        elif _integral(p * T / 100):
            new_m, why = round(p * T / 100), "percentage fits the paper total, marks do not"
        else:
            new_p, why = m / T * 100, "marks fit the paper total, percentage does not"
        d.at[i, "Marks"], d.at[i, "Pct"] = new_m, new_p
        log(r, f"Marks {m:g} and {p:g}% do not agree (paper total {T:g})",
            f"Used {new_m:g} marks = {new_p:.1f}% ({why})")

    # zero marks = absent; a test where nobody has marks was not held
    top = d.groupby("TestID").Marks.transform("max")
    held = (top > 0) | (d.Average_Marks.fillna(0) > 0)
    d["Status"] = np.where(d.Marks > 0, "Present", np.where(held, "Absent", "Not held"))

    # Class average / highest as % of paper total. Biology has no class average,
    # and its "Highest_Mark" is the paper total, so neither is a class figure.
    d["ClassAvgPct"] = d.Average_Marks / d.Total * 100
    d["HighestPct"] = (d.Highest_Mark / d.Total * 100).where(d.Average_Marks.notna())
    for r in d[(d.HighestPct > 100.5) & d.ClassOK].itertuples():
        log(r, f"Highest mark {r.Highest_Mark:g} is above the paper total {r.Total:g}",
            "Highest ignored for this test")
    d.loc[d.HighestPct > 100.5, "HighestPct"] = np.nan
    d.loc[~d.ClassOK, ["ClassAvgPct", "HighestPct"]] = np.nan
    d["VsAvg"] = d.Pct - d.ClassAvgPct
    d["ToHighest"] = d.HighestPct - d.Pct
    d["Rank"] = d.Rank.where((d.Rank > 0) & (d.Marks > 0))

    # On some Weekly days the sheet has one rank for the whole paper, repeated under
    # each subject. It counts once overall, and not as a subject or chapter rank.
    d["RankType"] = np.where(d.Rank.notna(), "Subject", "")
    ranked = d[(d.Exam_Type == "Weekly") & d.Rank.notna()]
    for _, g in ranked.groupby(["Course", "Date"]):
        per = g.groupby("Name")
        many = per.Subject.nunique() > 1
        if many.sum() >= 2 and (per.Rank.nunique()[many] == 1).all():
            d.loc[g.index[g.Name.isin(many[many].index)], "RankType"] = "Combined"
    shared = d.RankType == "Combined"
    d["RankSubject"] = d.Rank.mask(shared)
    d["RankOverall"] = d.Rank.mask(shared & d[shared].duplicated(["Name", "Date"]).reindex(d.index, fill_value=False))

    # Long runs where two classmates have the same rank and marks
    d["Suspect"] = False
    comp = d[(d.Status == "Present") & d.Average_Marks.notna()].sort_values(["Date", "TestID"])
    names = list(comp.Name.unique())
    usual = comp.groupby("Name").Rank.median()
    for x in range(len(names)):
        for y in range(x + 1, len(names)):
            a, b = (comp[comp.Name == names[k]].set_index("TestID") for k in (x, y))
            both = a.index.intersection(b.index, sort=False)
            eq = ((a.loc[both, "Marks"] == b.loc[both, "Marks"])
                  & (a.loc[both, "Rank"] == b.loc[both, "Rank"])).to_numpy()
            start = None
            for k, e in enumerate(list(eq) + [False]):
                if e and start is None:
                    start = k
                if not e and start is not None:
                    if k - start >= 5:
                        run = both[start:k]
                        r_mid = a.loc[run, "Rank"].median()
                        who, other = (names[x], names[y])
                        if abs(usual[names[y]] - r_mid) > abs(usual[names[x]] - r_mid):
                            who, other = other, who
                        mask = (d.Name == who) & d.TestID.isin(run)
                        d.loc[mask, "Suspect"] = True
                        for r in d[mask].itertuples():
                            log(r, f"Same rank and marks as {other}, {len(run)} tests in a row",
                                "Kept, but likely a copy-paste error: please check")
                    start = None

    d["Month"] = d.Date.dt.to_period("M").dt.to_timestamp()
    d = d.sort_values(["Date", "Course", "Subject", "Name"]).reset_index(drop=True)
    iss = pd.DataFrame(issues, columns=["SheetRow", "Name", "Date", "Subject", "Topic",
                                        "Problem", "Action"]).sort_values("SheetRow")
    iss["Date"] = [x.strftime("%d-%m-%Y") if isinstance(x, pd.Timestamp) and not pd.isna(x)
                   else str(x) for x in iss.Date]
    return d, iss.reset_index(drop=True)


# ------------------------------------------------------------------ statistics
def scored(d, absent_as_zero=False):
    """Rows that count towards averages."""
    return d[d.Status.isin(["Present", "Absent"] if absent_as_zero else ["Present"])]


def summary(d, by, absent_as_zero=False):
    """All headline statistics, grouped by one or more columns."""
    by = [by] if isinstance(by, str) else list(by)
    rows = []
    for k, g in d[d.Status != "Not held"].groupby(by, observed=True):
        s = scored(g, absent_as_zero)
        if s.empty:
            continue
        c = s[s.ClassAvgPct.notna()]
        h = s[s.HighestPct.notna()]
        p = s.Pct
        # subject and chapter figures cannot use a rank that covers several subjects
        rk = (g.RankSubject if {"Subject", "Chapter"} & set(by) else g.RankOverall).dropna()
        w = s[s.Total.notna()]
        row = dict(zip(by, k))
        row.update({
            "Tests held": len(g), "Tests taken": int((g.Status == "Present").sum()),
            "Average rank": rk.mean(), "Median rank": rk.median(), "Best rank": rk.min(),
            "Worst rank": rk.max(), "Times ranked 1st": int((rk == 1).sum()),
            "Top-3 ranks": int((rk <= 3).sum()), "Top-10 ranks": int((rk <= 10).sum()),
            "Top-10 (% of ranks)": (rk <= 10).mean() * 100 if len(rk) else np.nan, "Ranks counted": len(rk),
            "Attendance %": (g.Status == "Present").mean() * 100,
            "Average %": p.mean(), "Marks-weighted %": w.Marks.sum() / w.Total.sum() * 100,
            "Median %": p.median(), "Best %": p.max(), "Lowest %": p.min(),
            "Std dev": p.std(),
            "Tests 90%+": int((p >= 90).sum()), "Tests below 40%": int((p < 40).sum()),
            "Compared tests": len(c), "Student avg % (compared)": c.Pct.mean(),
            "Class avg %": c.ClassAvgPct.mean(), "Gap to class avg": c.VsAvg.mean(),
            "Above class avg (% of tests)": (c.VsAvg > 0).mean() * 100 if len(c) else np.nan,
            "Class highest %": h.HighestPct.mean(), "Gap to highest": h.ToHighest.mean(),
        })
        rows.append(row)
    return pd.DataFrame(rows)


def subject_matrix(d, absent_as_zero=False, values="Pct"):
    m = scored(d, absent_as_zero).pivot_table(index="Name", columns="Subject", values=values)
    return m[[s for s in SUBJECTS if s in m] + [s for s in m if s not in SUBJECTS]]


def trend(d, recent=10, absent_as_zero=False):
    """Latest N tests against the N before, per student and subject."""
    rows = []
    s = scored(d, absent_as_zero).sort_values("Date", kind="stable")
    for (name, sub), g in s.groupby(["Name", "Subject"]):
        n = min(recent, len(g) // 2)
        if n < 3:
            continue
        last, prev = g.Pct.iloc[-n:].mean(), g.Pct.iloc[-2 * n:-n].mean()
        vl, vp = g.VsAvg.iloc[-n:].mean(), g.VsAvg.iloc[-2 * n:-n].mean()
        r = g.RankSubject.dropna()
        k = min(recent, len(r) // 2)
        ra, rb = (r.iloc[-2 * k:-k].mean(), r.iloc[-k:].mean()) if k >= 3 else (np.nan, np.nan)
        rows.append({"Name": name, "Subject": sub, "Earlier avg rank": ra, "Recent avg rank": rb,
                     "Places gained": ra - rb, "Tests in each half": n,
                     "Earlier avg %": prev, "Recent avg %": last, "Change": last - prev,
                     "Change vs class": vl - vp})
    return pd.DataFrame(rows, columns=["Name", "Subject", "Earlier avg rank", "Recent avg rank",
                                       "Places gained", "Tests in each half", "Earlier avg %",
                                       "Recent avg %", "Change", "Change vs class"])


def observations(d, name, absent_as_zero=False):
    """Plain-language findings for one student."""
    g = d[d.Name == name]
    out = []
    subs = summary(g, "Subject", absent_as_zero)
    if subs.empty:
        return out
    all_ = summary(g, "Name", absent_as_zero).iloc[0]
    if all_["Ranks counted"]:
        out.append(f"Average rank {all_['Average rank']:.1f}: ranked 1st {all_['Times ranked 1st']} times, and in the "
                   f"top 10 in {all_['Top-10 ranks']} of {all_['Ranks counted']} ranked tests.")
    rs = subs[subs["Average rank"].notna()].sort_values("Average rank")
    if len(rs) > 1:
        a, b = rs.iloc[0], rs.iloc[-1]
        out.append(f"Best subject by rank is {a.Subject} (average rank {a['Average rank']:.1f}); "
                   f"weakest is {b.Subject} ({b['Average rank']:.1f}).")
    ch = summary(g, ["Subject", "Chapter"], absent_as_zero)
    ch = ch[(ch["Ranks counted"] >= 2) & ~ch.Chapter.isin(["Mixed / combined test", "Topic unclear"])]
    if len(ch) >= 4:
        ch = ch.sort_values("Average rank", ascending=False)
        f = lambda x: ", ".join(f"{r['Chapter']} ({r['Average rank']:.1f})" for r in x.to_dict("records"))
        out.append("Chapters with the weakest average rank: " + f(ch.head(3)) + ".")
        out.append("Chapters with the best average rank: " + f(ch.tail(3).iloc[::-1]) + ".")
    t = trend(g, absent_as_zero=absent_as_zero)
    for r in t[t["Places gained"].abs() >= 3].to_dict("records"):
        x = r["Places gained"]
        out.append(f"{r['Subject']} rank has {'improved' if x > 0 else 'slipped'} from {r['Earlier avg rank']:.1f} to "
                   f"{r['Recent avg rank']:.1f} on average in the latest tests.")
    subs = subs.sort_values("Average %", ascending=False)
    if len(subs) > 1:
        a, b = subs.iloc[0], subs.iloc[-1]
        out.append(f"By marks, the highest-scoring subject is {a.Subject} ({a['Average %']:.1f}%); "
                   f"lowest is {b.Subject} ({b['Average %']:.1f}%).")
    comp = subs[subs["Gap to class avg"].notna()].sort_values("Gap to class avg")
    for r in comp.to_dict("records"):
        gap = r["Gap to class avg"]
        where = ("about level with" if abs(gap) < 1 else
                 f"{abs(gap):.1f} points {'above' if gap > 0 else 'below'}")
        out.append(f"{r['Subject']}: {where} the class average, across {r['Compared tests']} tests.")
    for r in t[t.Change.abs() >= 8].to_dict("records"):
        n = r["Tests in each half"]
        out.append(f"{r['Subject']} marks are {'up' if r['Change'] > 0 else 'down'} {abs(r['Change']):.1f} points: "
                   f"last {n} tests against the {n} before.")
    missed = int((g.Status == "Absent").sum())
    if missed:
        out.append(f"Missed {missed} of {int((g.Status != 'Not held').sum())} tests "
                   "(zero marks are read as absent).")
    if g.Suspect.any():
        out.append(f"{int(g.Suspect.sum())} results look copied from a classmate and need checking; "
                   "they pull these figures.")
    return out
