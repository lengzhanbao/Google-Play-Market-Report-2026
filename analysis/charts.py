import os
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", str(Path(__file__).resolve().parents[1] / ".cache/matplotlib"))
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import matplotlib.ticker as mt
import numpy as np
import pandas as pd

from model import BANDS, MODES

NAVY, TEAL, BLUE, AMBER, SLATE, PALE = "#172D30", "#23746C", "#446787", "#B95C40", "#425B60", "#E4E9E6"
PURPLE = "#826A94"
MODE_COLORS = ["#CCD7D4", "#479084", "#76A1C2", "#264B6C", "#BD694E", "#A592AE"]
GAP_COLORS = [AMBER, TEAL]
PCT = mt.PercentFormatter(1, decimals=0)
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "legend.fontsize": 10, "text.color": NAVY,
                     "axes.labelcolor": SLATE, "axes.edgecolor": PALE, "axes.axisbelow": True,
                     "axes.titlesize": 12, "axes.titleweight": "bold", "axes.spines.top": False,
                     "axes.spines.right": False, "axes.spines.left": False, "axes.spines.bottom": False,
                     "xtick.color": SLATE, "ytick.color": SLATE, "xtick.major.size": 0,
                     "ytick.major.size": 0, "grid.color": PALE, "grid.linewidth": .85,
                     "legend.frameon": False, "legend.labelcolor": SLATE, "figure.facecolor": "white"})


def figure(columns=1, heights=5.1):
    return plt.subplots(1, columns, figsize=(11.35, heights), layout="constrained")


def hbar(ax, series, label, fmt=None, color=TEAL):
    shown = series.iloc[::-1]
    bars = ax.barh(shown.index, shown, height=.64, color=color)
    ax.set_xlabel(label, loc="right")
    ax.grid(axis="x")
    ax.margins(x=.20)
    if fmt:
        ax.bar_label(bars, labels=[fmt(x) for x in shown], padding=5, color=NAVY, fontsize=10.5)


def stacked(ax, frame, ylabel=None):
    totals = np.zeros(len(frame))
    for i, mode in enumerate(MODES):
        values = frame[mode].to_numpy()
        ax.barh(frame.index, values, left=totals, height=.65, color=MODE_COLORS[i], label=mode)
        totals += values
    ax.invert_yaxis()
    ax.set_xlim(0, 1)
    ax.xaxis.set_major_formatter(PCT)
    ax.grid(axis="x")
    if ylabel:
        ax.set_xlabel(ylabel)
    handles, labels = ax.get_legend_handles_labels()
    shown = [(h, label) for h, label in zip(handles, labels) if frame[label].sum() > 0]
    if shown:
        ax.legend(*zip(*shown), loc="lower left", bbox_to_anchor=(0, 1.01), ncol=min(6, len(shown)))


def pivot(data, idx, values="share"):
    return data.pivot(index=idx, columns="mode", values=values).reindex(columns=MODES).fillna(0)


def pct(x):
    return f"{x:.2%}" if 0 < x < .001 else f"{x:.1%}"


def compact(x):
    if x >= 1e9:
        return f"{x/1e9:g}B"
    if x >= 1e6:
        return f"{x/1e6:g}M"
    if x >= 1e3:
        return f"{x/1e3:g}K"
    return f"{x:,.0f}"


def save(fig, path, name):
    if int(name[:2]) in {4, 5, 9, 13, 15, 16, 18, 23}:
        fig.set_size_inches(13.25, 4.4)
    fig.savefig(path / f"{name}.png", dpi=185, facecolor="white", pad_inches=.10)
    plt.close(fig)


def log_format(ax):
    ax.xaxis.set_major_formatter(mt.FuncFormatter(lambda x, _: compact(x)))


def chart_market(m, t, q, path):
    g = t["genre"]
    fig, ax = figure()
    missing = t["missing_fields"].query("missing > 0").sort_values("share", ascending=False).set_index("field").share
    hbar(ax, missing, "Share of raw rows", pct, BLUE)
    ax.xaxis.set_major_formatter(PCT)
    save(fig, path, "01_missing_fields")

    fig, ax = figure()
    visibility = t["rating_band"].visibility.dropna().reindex(BANDS).dropna()
    bars = ax.bar(visibility.index, visibility, width=.57, color=[PALE, "#BDD0E6", "#86A8CE", BLUE, TEAL][:len(visibility)])
    ax.bar_label(bars, labels=[pct(v) for v in visibility], padding=6, color=SLATE, fontweight="bold")
    ax.yaxis.set_major_formatter(PCT)
    ax.set_ylim(0, 1.10)
    ax.set_ylabel("Applications with a visible score")
    ax.set_xlabel("Public install band, grouped")
    ax.grid(axis="y")
    save(fig, path, "02_rating_visibility")

    fig, ax = figure()
    hbar(ax, g.apps.head(12), "Applications", lambda v: f"{v:,.0f}")
    save(fig, path, "03_category_supply")

    fig, ax = figure()
    top = g.sort_values("floor_share", ascending=False).head(11).iloc[::-1]
    y = np.arange(len(top))
    ax.hlines(y, top.app_share, top.floor_share, color="#CCD9E9", lw=2.3)
    ax.scatter(top.app_share, y, color=BLUE, s=65, label="Share of apps", zorder=4)
    ax.scatter(top.floor_share, y, color=AMBER, s=74, marker="D", label="Share of install floors", zorder=4)
    for label, row in top.iloc[[-1]].iterrows():
        ax.annotate(pct(row.floor_share), (row.floor_share, top.index.get_loc(label)),
                    xytext=(9, -3), textcoords="offset points", color=NAVY, fontsize=10)
    ax.margins(x=.11)
    ax.xaxis.set_major_locator(mt.MaxNLocator(nbins=5, steps=[1, 2, 5, 10]))
    ax.set_yticks(y, top.index)
    ax.xaxis.set_major_formatter(PCT)
    ax.legend(loc="lower right")
    ax.grid(axis="x")
    save(fig, path, "04_supply_vs_scale")

    fig, ax = figure(2)
    bands = t["install_bands"].set_index("installs")
    for a, col, title, color in [(ax[0], "app_share", "Applications", BLUE), (ax[1], "floor_share", "Summed install floors", TEAL)]:
        hbar(a, bands[col], "Share within sample", None, color)
        a.set_title(title, loc="left")
        a.xaxis.set_major_formatter(PCT)
    save(fig, path, "05_install_bands")

    fig, ax = figure()
    labels = g.query("rated >= 200").head(10).index
    if len(labels) == 0:
        labels = g.query("rated > 0").head(10).index
    groups = [m.loc[m.genre.eq(name), "score"].dropna().to_numpy() for name in labels[::-1]]
    if groups:
        ax.boxplot(groups, orientation="horizontal", tick_labels=labels[::-1], showfliers=False,
                   patch_artist=True, boxprops={"facecolor": "#DCE9F5", "edgecolor": BLUE},
                   medianprops={"color": TEAL, "linewidth": 2}, whiskerprops={"color": BLUE},
                   capprops={"color": BLUE})
    ax.set_xlabel("Visible score (stars)")
    ax.set_xlim(.9, 5.1)
    ax.grid(axis="x")
    save(fig, path, "06_genre_ratings")

    fig, ax = figure(2)
    age = t["age"].apps.dropna()
    hbar(ax[0], age, "Applications", lambda v: f"{v:,.0f}", BLUE)
    ax[0].set_title("Product age", loc="left")
    maint = t["maintenance"].reindex(["0–90d", "91–365d", "366d+", "Unknown"]).dropna(subset=["apps"])
    hbar(ax[1], maint.reach_1m, "Share at 1M+ install floor", pct)
    ax[1].set_title("Scale by last-update recency", loc="left")
    ax[1].xaxis.set_major_formatter(PCT)
    save(fig, path, "07_lifecycle")


def chart_competition(m, t, q, portfolio, path):
    g = t["genre"]
    fig, ax = figure(2)
    eligible = g.query("apps >= 200")
    hbar(ax[0], eligible.app_hhi.nlargest(8), "App-level HHI", lambda n: f"{n:,.0f}", BLUE)
    hbar(ax[1], eligible.dev_hhi.nlargest(8), "Developer-level HHI", lambda n: f"{n:,.0f}", TEAL)
    ax[0].set_title("Most concentrated by app", loc="left")
    ax[1].set_title("Most concentrated by developer", loc="left")
    save(fig, path, "08_concentration")

    fig, ax = figure()
    ax.plot([0, 1], [0, 1], color="#ABB9CC", ls="--", label="Equal distribution")
    sample = [("Full sample", m, NAVY, 2.6)]
    for genre, color in zip(eligible.app_gini.agg(["idxmax", "idxmin"]), [AMBER, TEAL]):
        sample.append((genre, m[m.genre.eq(genre)], color, 1.8))
    for label, data, color, width in sample:
        levels = np.sort(data.install_floor)
        x = np.linspace(0, 1, len(levels) + 1)
        y = np.r_[0, levels.cumsum() / levels.sum()]
        ax.plot(x, y, color=color, lw=width, label=label)
    ax.set(xlim=(0, 1), ylim=(0, 1), xlabel="Cumulative share of apps", ylabel="Cumulative share of install floors")
    ax.xaxis.set_major_formatter(PCT)
    ax.yaxis.set_major_formatter(PCT)
    ax.grid()
    ax.legend(loc="upper left")
    save(fig, path, "09_lorenz")

    fig, ax = figure(2)
    y = t["release_year"]
    ax[0].bar(y.index, y.apps, color=[BLUE if x != q["snapshot_year"] else AMBER for x in y.index])
    ax[0].set_title("Applications observed in snapshot", loc="left")
    ax[0].grid(axis="y")
    ax[1].plot(y.index, y.reach_100k, "o-", color=TEAL, label="100K+")
    ax[1].plot(y.index, y.reach_1m, "o-", color=BLUE, label="1M+")
    ax[1].yaxis.set_major_formatter(PCT)
    ax[1].set_title("High-install band participation", loc="left")
    ax[1].legend()
    ax[1].grid(axis="y")
    for a in ax:
        a.xaxis.set_major_locator(mt.MaxNLocator(integer=True, nbins=5))
        a.set_xlabel("Release year (snapshot year is partial)")
    save(fig, path, "10_release_cohorts")

    fig, ax = figure()
    ax.scatter(portfolio.apps, portfolio.install_floor, s=10, color="#7094B8", alpha=.26, linewidth=0)
    for name, row in t["portfolio_cases"].head(3).iterrows():
        ax.scatter(row.apps, row.install_floor, color=TEAL, s=58, zorder=3)
        ax.annotate(row.developer[:34], (row.apps, row.install_floor), xytext=(5, 3),
                    textcoords="offset points", fontsize=8, color=NAVY)
    ax.set(xscale="log", yscale="log", xlabel="Apps in observed portfolio (log)", ylabel="Summed install floors (log)")
    ax.yaxis.set_major_formatter(mt.FuncFormatter(lambda x, _: compact(x)))
    ax.grid()
    save(fig, path, "11_developer_scale")

    fig, ax = figure()
    ax.scatter(g.app_cr4, g.dev_cr4, s=18 + np.sqrt(g.apps) * 1.35,
               c=np.log10(g.apps), cmap="GnBu", alpha=.8, edgecolors="#47738B", linewidth=.65)
    ax.plot([0, 1], [0, 1], color="#ACBDD0", ls="--", lw=1)
    for name in (g.dev_cr4 - g.app_cr4).nlargest(4).index:
        row = g.loc[name]
        ax.annotate(name, (row.app_cr4, row.dev_cr4), xytext=(5, 4), textcoords="offset points", fontsize=8)
    ax.set(xlim=(0, 1.02), ylim=(0, 1.02), xlabel="Top 4 apps’ share of category install floors",
           ylabel="Top 4 developers’ share of category install floors")
    ax.xaxis.set_major_formatter(PCT)
    ax.yaxis.set_major_formatter(PCT)
    ax.grid()
    save(fig, path, "12_competition_matrix")


def chart_monetization(t, q, path):
    fig, ax = figure()
    x = t["mode"].app_share
    labels = [MODE_COLORS[MODES.index(mode)] for mode in x.index][::-1]
    hbar(ax, x, "Share of all eligible apps", pct, labels)
    ax.xaxis.set_major_formatter(PCT)
    save(fig, path, "13_monetization_mix")

    fig, ax = figure()
    frame = pivot(t["genre_mode"], "genre").reindex(t["genre"].head(12).index)
    stacked(ax, frame, "Share within genre")
    save(fig, path, "14_genre_monetization")

    fig, ax = figure(2)
    ad = t["ad_strata"].loc[t["ad_strata"].included].sort_values("gap", ignore_index=True)
    colors = np.where(ad.gap.lt(0), AMBER, TEAL)
    ax[0].scatter(ad.gap, np.arange(len(ad)), s=12 + np.sqrt(ad.weight) * 3,
                  color=colors, alpha=.75, linewidth=0)
    ax[0].axvline(0, lw=1, color="#9AAAC0")
    if q["ad"]["weighted_gap"] is not None:
        ax[0].axvline(q["ad"]["weighted_gap"], lw=1.7, ls="--", color=BLUE,
                      label=f"{q['ad']['weighted_gap']:+.3f} stars, weighted gap")
        ax[0].legend(loc="upper left")
    ax[0].set(xlabel="Ads minus no ads (mean stars)", ylabel="Eligible strata, ranked",
              title="Within genre and grouped install band")
    ax[0].grid(axis="x")
    coverage = pd.Series({"Ads": q["ad"]["coverage_ads"], "No ads": q["ad"]["coverage_no_ads"]})
    hbar(ax[1], coverage, "Share of free apps in group", pct, [BLUE, TEAL])
    ax[1].set_title("Visible ratings", loc="left")
    ax[1].xaxis.set_major_formatter(PCT)
    save(fig, path, "15_ads_score_gap")

    fig, ax = figure()
    frame = (t["mode_band"].pivot(index="mode", columns="band", values="share")
             .reindex(index=t["mode"].index, columns=BANDS).fillna(0))
    colors = ["#E4ECE9", "#C3D9D4", "#77ABA5", "#407F78", "#164840"]
    left = np.zeros(len(frame))
    for name, color in zip(BANDS, colors):
        ax.barh(frame.index, frame[name], left=left, height=.65, color=color, label=name)
        left += frame[name]
    ax.invert_yaxis()
    ax.legend(loc="lower center", bbox_to_anchor=(.5, 1.01), ncol=5)
    ax.set_xlabel("Share within monetization configuration")
    ax.xaxis.set_major_formatter(PCT)
    ax.set_xlim(0, 1)
    ax.grid(axis="x")
    save(fig, path, "16_install_mix_by_mode")

    fig, ax = figure(2)
    hbar(ax[0], t["paid_price_distribution"].apps, "Apps with valid USD price", lambda v: f"{v:,.0f}", TEAL)
    ax[0].set_title("Price distribution", loc="left")
    sample = t["paid_price_genre"].sort_values("n", ascending=False).head(8).iloc[::-1]
    ys = np.arange(len(sample))
    ax[1].hlines(ys, sample.q25, sample.q75, color="#A6C2D8", linewidth=4)
    ax[1].scatter(sample["median"], ys, color=BLUE, s=47, zorder=3)
    ax[1].set_yticks(ys, sample.index)
    ax[1].set_xlabel("USD")
    ax[1].set_title("Median and middle 50% by genre", loc="left")
    ax[1].grid(axis="x")
    save(fig, path, "17_paid_prices")

    fig, ax = figure(2, heights=4.7)
    segment = pivot(t["segment_mode"], "segment")
    stacked(ax[0], segment, "Share within segment")
    ax[0].legend_.set_visible(False)
    cohort = pivot(t["cohort_mode"], "cohort")
    yr = q["snapshot_year"]
    order = [f"≤{yr-4}", f"{yr-3}–{yr-1}", f"{yr} YTD", "Unknown"]
    stacked(ax[1], cohort.reindex(order).dropna(how="all"), "Share within release cohort")
    ax[1].legend_.set_visible(False)
    ax[0].set_title("Games and non-games", loc="left")
    ax[1].set_title("Release cohorts", loc="left")
    handles, labels = ax[0].get_legend_handles_labels()
    shown = [(h, label) for h, label in zip(handles, labels) if segment[label].sum() > 0]
    fig.legend(*zip(*shown), loc="outside upper center", ncol=len(shown))
    save(fig, path, "18_segment_cohort_mix")


def chart_portfolio(m, t, portfolio, path):
    fig, ax = figure(2)
    size = pd.cut(portfolio.apps, [0, 1, 4, 19, np.inf], labels=["1", "2–4", "5–19", "20+"])
    groups = portfolio.groupby(size, observed=False).agg(devs=("apps", "size"), floor=("install_floor", "sum"))
    for a, col, color, title in [(ax[0], "devs", BLUE, "Observed developer count"),
                                  (ax[1], "floor", TEAL, "Observed install-floor share")]:
        hbar(a, groups[col] / groups[col].sum(), "Share across size tiers", pct, color)
        a.xaxis.set_major_formatter(PCT)
        a.set_title(title, loc="left")
    save(fig, path, "19_portfolio_sizes")

    fig, ax = figure()
    bd = ["Specialist", "Intermediate", "Diversified"]
    dp = ["Balanced", "Intermediate", "Hit-dependent"]
    types = (t["portfolio_types"].pivot(index="breadth", columns="dependency", values="developers")
             .reindex(index=bd, columns=dp).fillna(0))
    heat = ax.imshow(types, cmap="GnBu", aspect="auto")
    ax.set_xticks(range(len(dp)), dp)
    ax.set_yticks(range(len(bd)), bd)
    for i, row in enumerate(types.to_numpy()):
        for j, value in enumerate(row):
            shade = "white" if value > .62 * types.max().max() else NAVY
            ax.text(j, i, f"{value:,.0f}", ha="center", va="center", color=shade, fontsize=16, fontweight="bold")
    ax.set(xlabel="Install-floor dependency", ylabel="Genre breadth")
    fig.colorbar(heat, ax=ax, shrink=.78, label="Developers with 3+ observed apps")
    save(fig, path, "20_portfolio_types")

    fig, ax = figure()
    cases = t["portfolio_cases"].copy()
    group_colors = {"Install scale": TEAL, "Catalog size": BLUE, "Diversified": PURPLE, "Balanced": AMBER}
    cases["label"] = [f"{idx+1:02}  {name[:38]}" for idx, name in enumerate(cases.developer)]
    for name, data in cases.groupby("selection", sort=False):
        ax.scatter(data.top_app_share, data.label, color=group_colors[name], s=28 + np.sqrt(data.apps)*6, label=name)
    ax.axvline(.4, ls="--", color="#AABBD0")
    ax.axvline(.7, ls="--", color="#AABBD0")
    ax.invert_yaxis()
    ax.set_xlim(0, 1)
    ax.xaxis.set_major_formatter(PCT)
    ax.legend(loc="lower right", ncol=2)
    ax.set_xlabel("Largest app’s share of developer install floors (bubble size = app count)")
    ax.grid(axis="x")
    save(fig, path, "21_portfolio_cases")

    fig, ax = figure()
    case = cases.set_index("label")[["ads", "iap", "update90"]].rename(
        columns={"ads": "Ads", "iap": "IAP", "update90": "Updated ≤90 days"})
    values = case.to_numpy(dtype=float, na_value=np.nan)
    heat = ax.imshow(values, cmap="GnBu", vmin=0, vmax=1, aspect="auto")
    ax.set_xticks(range(len(case.columns)), case.columns)
    ax.set_yticks(range(len(case)), case.index)
    for i, row in enumerate(values):
        for j, value in enumerate(row):
            label = f"{value:.0%}" if np.isfinite(value) else "—"
            ax.text(j, i, label, ha="center", va="center", color="white" if value > .65 else NAVY)
    fig.colorbar(heat, ax=ax, shrink=.82, format=PCT, label="Share of observable portfolio")
    save(fig, path, "22_case_operating_mix")


def chart_opportunity(t, q, path):
    o = t["opportunities"]
    fig, ax = figure()
    for marker, col, table, legend in [("o", PALE, o.loc[~o.priority], "Other genres"),
                                       ("s", BLUE, o.loc[o.priority & ~o.robust_shortlist], "Developer screen only"),
                                       ("D", TEAL, o.loc[o.robust_shortlist], "Both screens")]:
        if len(table):
            ax.scatter(table.reach_100k, table.dev_cr4, color=col, marker=marker, edgecolors=SLATE, linewidth=.6,
                       s=23 + np.sqrt(table.apps) * 2.1, label=legend, alpha=.88, zorder=4)
    ax.axvline(q["opportunity_x"], ls="--", color="#97ADBF")
    ax.axhline(q["opportunity_y"], ls="--", color="#97ADBF")
    for index, (name, row) in enumerate(o.head(4).iterrows()):
        ax.annotate(name, (row.reach_100k, row.dev_cr4), xytext=(8, -13 if index == 0 else 7),
                    textcoords="offset points", fontsize=10, color=NAVY)
    ax.set(xlabel="100K+ share of recent, observed launches", ylabel="Top 4 developers’ share of genre install floors",
           xlim=(0, min(1.03, max(.55, o.reach_100k.max() + .10))), ylim=(0, 1.02))
    ax.xaxis.set_major_formatter(PCT)
    ax.yaxis.set_major_formatter(PCT)
    ax.grid()
    ax.legend(loc="upper right")
    save(fig, path, "23_opportunity_matrix")

    fig, ax = figure(2)
    short = o.loc[o.robust_shortlist].head(10)
    hbar(ax[0], short.reach_100k, "100K+ among recent launches", pct)
    ax[0].set_title("Recent product scale", loc="left")
    ax[0].xaxis.set_major_formatter(PCT)
    hbar(ax[1], short.dev_cr4, "Top 4 developers’ share", pct, BLUE)
    ax[1].set_title("Developer concentration", loc="left")
    ax[1].xaxis.set_major_formatter(PCT)
    save(fig, path, "24_opportunity_shortlist")


def draw_all(m, tables, qa, portfolio, destination):
    destination.mkdir(parents=True, exist_ok=True)
    chart_market(m, tables, qa, destination)
    chart_competition(m, tables, qa, portfolio, destination)
    chart_monetization(tables, qa, destination)
    chart_portfolio(m, tables, portfolio, destination)
    chart_opportunity(tables, qa, destination)
