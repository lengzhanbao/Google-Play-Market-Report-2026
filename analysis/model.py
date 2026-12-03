import argparse
import hashlib
import json
import sqlite3
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
FIELDS = """app_id title developer developer_domain genre is_game installs score ratings
reviews free price currency contains_ads offers_iap content_rating released last_updated
fliar_profile_url""".split()
MODES = ["Free basic", "Ads only", "IAP only", "Ads + IAP", "Paid download", "Unknown"]
BANDS = ["1K–<10K", "10K–<100K", "100K–<1M", "1M–<10M", "10M+"]
BOOLS = ["is_game", "free", "contains_ads", "offers_iap"]


def args():
    parser = argparse.ArgumentParser(description="Generate a Google Play snapshot report.")
    parser.add_argument("--input", type=Path, default=ROOT / "data/google_play_apps_2026_sample.csv")
    parser.add_argument("--as-of", default="2026-06-08", help="Snapshot reference date, YYYY-MM-DD")
    parser.add_argument("--output", type=Path, default=ROOT, help="Output root for figures, results and report")
    parser.add_argument("--font", type=Path, help="Path to a Chinese TrueType font")
    return parser.parse_args()


def normalized_name(value):
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def clean(path, as_of):
    raw = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    if not set(FIELDS).issubset(raw.columns):
        raise ValueError(f"Missing source fields: {', '.join(sorted(set(FIELDS) - set(raw.columns)))}")
    snapshot = pd.Timestamp(as_of)
    if raw.empty or pd.isna(snapshot):
        raise ValueError("A non-empty snapshot and a valid cutoff date are required.")

    keys = raw.app_id.str.strip()
    valid_keys = keys.ne("")
    candidates = raw.loc[valid_keys].assign(app_id=keys[valid_keys]).copy()
    # Keep the latest visible row per package, with completeness and input order as tie-breakers.
    candidates["_date"] = pd.to_datetime(candidates.last_updated, format="%Y-%m-%d", errors="coerce")
    candidates["_date"] = candidates._date.where(candidates._date.le(snapshot))
    candidates["_filled"] = candidates[FIELDS].ne("").sum(axis=1)
    d = (candidates.sort_values(["_date", "_filled"], ascending=False, na_position="last", kind="stable")
         .drop_duplicates("app_id").sort_index().drop(columns=["_date", "_filled"]).copy())
    if d.empty:
        raise ValueError("No usable application IDs.")

    with path.open("rb") as source_file:
        checksum = hashlib.file_digest(source_file, "sha256").hexdigest()
    qa = {"source_file": path.name, "sha256": checksum,
          "as_of": snapshot.date().isoformat(), "rows_raw": len(raw), "columns_raw": len(raw.columns),
          "rows_clean": len(d), "blank_ids": int((~valid_keys).sum()),
          "duplicate_ids": len(candidates) - len(d), "identical_duplicate_rows": int(raw.duplicated().sum())}
    missing = raw.apply(lambda col: int(col.str.strip().eq("").sum()))
    missing = missing.rename("missing").rename_axis("field").reset_index()
    missing["share"] = missing.missing / len(raw)

    for col in BOOLS:
        source = d[col].str.strip().str.casefold()
        d[col] = source.map({"true": True, "false": False}).astype("boolean")
        qa[f"{col}_unknown"] = int(d[col].isna().sum())

    install = d.installs.str.strip().str.extract(r"^([0-9]+|[1-9][0-9]{0,2}(?:,[0-9]{3})+)\+$")[0]
    d["install_floor"] = pd.to_numeric(install.str.replace(",", ""), errors="coerce")
    d["install_floor"] = d.install_floor.where(d.install_floor.ge(1000))
    qa["install_invalid_or_out_of_scope"] = int(d.install_floor.isna().sum())
    d["band"] = pd.cut(d.install_floor, [1000, 10000, 100000, 1000000, 10000000, np.inf],
                      labels=BANDS, right=False)
    d["eligible"] = d.install_floor.notna()
    d["reach_100k"] = d.install_floor.ge(100000).where(d.eligible)
    d["reach_1m"] = d.install_floor.ge(1000000).where(d.eligible)
    d["genre"] = d.genre.str.strip().replace("", "Unknown")
    d["segment"] = d.is_game.map({True: "Games", False: "Non-games"}).fillna("Unknown")

    for col, lo, hi in [("score", 1, 5), ("ratings", 0, np.inf), ("reviews", 0, np.inf),
                        ("price", 0, np.inf)]:
        num = pd.to_numeric(d[col], errors="coerce")
        good = num.between(lo, hi) & np.isfinite(num)
        if col in {"reviews", "ratings"}:
            good &= num.mod(1).eq(0)
        qa[f"{col}_invalid"] = int((d[col].str.strip().ne("") & ~good).sum())
        d[col] = num.where(good)
    qa["score_missing"] = int(d.score.isna().sum())
    qa["rating_count_without_score"] = int((d.ratings.notna() & d.score.isna()).sum())
    qa["reviews_above_ratings"] = int(d.reviews.gt(d.ratings).sum())
    d["rating_participation"] = d.ratings.div(d.install_floor)
    qa["rating_proxy_above_one"] = int(d.rating_participation.gt(1).sum())
    qa["free_positive_price"] = int((d.free.eq(True) & d.price.gt(0)).sum())
    qa["paid_zero_or_missing"] = int((d.free.eq(False) & ~d.price.gt(0)).sum())
    d["currency"] = d.currency.str.upper().str.strip()
    d["price_usd_paid"] = d.price.where(d.free.eq(False) & d.currency.eq("USD") & d.price.gt(0))

    for col in ["released", "last_updated"]:
        dates = pd.to_datetime(d[col], format="%Y-%m-%d", errors="coerce")
        valid = dates.between(pd.Timestamp("2008-10-01"), snapshot)
        qa[f"{col}_invalid"] = int((d[col].str.strip().ne("") & ~valid).sum())
        d[col] = dates.where(valid)
    inconsistent = d.last_updated.lt(d.released)
    qa["update_before_release"] = int(inconsistent.sum())
    qa["released_missing"] = int(d.released.isna().sum())
    qa["source_max_update"] = d.last_updated.max().date().isoformat() if d.last_updated.notna().any() else None
    d["age_days"] = (snapshot - d.released).dt.days
    d["maintenance_days"] = (snapshot - d.last_updated.where(~inconsistent)).dt.days
    d["updated_90d"] = d.maintenance_days.le(90).where(d.maintenance_days.notna())
    d["release_year"] = d.released.dt.year.astype("Int64")

    flags = d[["free", "contains_ads", "offers_iap"]]
    d["mode"] = "Unknown"
    free, ads, iap = (flags[col] for col in flags)
    for state, label in [(~ads & ~iap, "Free basic"), (ads & ~iap, "Ads only"),
                         (~ads & iap, "IAP only"), (ads & iap, "Ads + IAP")]:
        d.loc[free & flags.notna().all(axis=1) & state, "mode"] = label
    d.loc[~free, "mode"] = "Paid download"

    names = d.developer.map(normalized_name)
    domains = d.developer_domain.str.strip().str.lower().str.removeprefix("www.").str.rstrip(".")
    domains = domains.where(domains.str.fullmatch(r"[a-z0-9.-]+\.[a-z0-9-]{2,}"), "")
    known = pd.DataFrame({"name": names, "domain": domains}).query("name != '' and domain != ''")
    domain_counts = known.groupby("name").domain.nunique()
    unique = known.loc[known.name.map(domain_counts).eq(1)].drop_duplicates("name").set_index("name").domain
    identity_domain = domains.mask(domains.eq(""), names.map(unique).fillna(""))
    generic = names.isin(["", "individual developer", "unknown", "developer", "anonymous", "n/a"])
    d["developer_name_key"] = names.where(~generic, "app:" + d.app_id)
    d["developer_key"] = "name:" + names + "|" + identity_domain
    d.loc[generic, "developer_key"] = ("domain:" + identity_domain).where(identity_domain.ne(""), "app:" + d.app_id)
    qa["developer_domain_blank_or_invalid"] = int(domains.eq("").sum())
    qa["developer_names_multiple_domains"] = int(domain_counts.gt(1).sum())
    qa["developer_rows_inferred_domain"] = int((domains.eq("") & identity_domain.ne("")).sum())
    qa["developer_rows_app_fallback"] = int(d.developer_key.str.startswith("app:").sum())
    qa["maintenance_missing"] = int(d.maintenance_days.isna().sum())
    qa["eligible_apps"] = int(d.eligible.sum())
    return d, qa, missing


def concentration(values):
    values = np.sort(np.asarray(values, dtype=float))
    total = values.sum()
    n = len(values)
    if total <= 0 or n == 0:
        return {"hhi": np.nan, "cr4": np.nan, "cr10": np.nan, "gini": np.nan}
    shares = values / total
    return {"hhi": 10000 * (shares ** 2).sum(), "cr4": shares[-4:].sum(),
            "cr10": shares[-10:].sum(), "gini": max(0.0, 2 * np.dot(np.arange(1, n + 1), shares) / n - (n + 1) / n)}


def app_stats(d):
    return d.agg(apps=("app_id", "size"), install_floor=("install_floor", "sum"),
                 median_floor=("install_floor", "median"), reach_100k=("reach_100k", "mean"),
                 reach_1m=("reach_1m", "mean"), rated=("score", "count"),
                 mean_score=("score", "mean"), median_score=("score", "median"),
                 update90=("updated_90d", "mean"))


def compare_ad_scores(market, adjust_iap=False):
    eligible = market.loc[market.free.eq(True) & market.contains_ads.notna()].copy()
    eligible["scored"] = eligible.score.notna()
    keys = ["genre", "band"] + (["offers_iap"] if adjust_iap else [])
    grouped = eligible.groupby(keys + ["contains_ads"], observed=True).agg(
        total=("app_id", "size"), rated=("scored", "sum"), mean=("score", "mean"))
    groups = grouped.unstack("contains_ads").reindex(
        columns=pd.MultiIndex.from_product([["total", "rated", "mean"], [False, True]]))
    groups.columns = [f"{metric}_{'ads' if has_ads else 'no_ads'}" for metric, has_ads in groups.columns]
    groups = groups.reset_index()
    groups["included"] = groups[["rated_no_ads", "rated_ads"]].fillna(0).min(axis=1).ge(20)
    groups["gap"] = groups.mean_ads - groups.mean_no_ads
    groups["weight"] = groups[["rated_no_ads", "rated_ads"]].min(axis=1).where(groups.included, 0)
    groups["weighted_gap"] = groups.gap * groups.weight
    included = groups.loc[groups.included]
    pooled = eligible.groupby("contains_ads").agg(n=("app_id", "size"), rated=("score", "count"),
                                                 score=("score", "mean")).reindex([False, True])
    counts = {"strata": len(included), "rated_in_strata": int(included[["rated_no_ads", "rated_ads"]].sum().sum()),
              "lower_gap_strata": int(included.gap.lt(0).sum()),
              "weighted_gap": float(included.weighted_gap.sum() / included.weight.sum()) if len(included) else None,
              "pooled_gap": float(pooled.score.diff().iloc[-1]) if pooled.score.notna().all() else None,
              "rated_ads": int(pooled.rated.iloc[1]) if pd.notna(pooled.rated.iloc[1]) else 0,
              "rated_no_ads": int(pooled.rated.iloc[0]) if pd.notna(pooled.rated.iloc[0]) else 0,
              "coverage_ads": float(pooled.rated.iloc[1] / pooled.n.iloc[1]),
              "coverage_no_ads": float(pooled.rated.iloc[0] / pooled.n.iloc[0])}
    return groups, counts


def build_tables(d, qa, missing):
    m = d.loc[d.eligible].copy()
    if m.empty:
        raise ValueError("No installation bands at or above 1,000 were found.")
    m["updated"] = np.select([m.maintenance_days.le(90), m.maintenance_days.le(365), m.maintenance_days.gt(365)],
                            ["0–90d", "91–365d", "366d+"], default="Unknown")
    m["aged"] = pd.cut(m.age_days, [-1, 365, 3 * 365, 6 * 365, 10 * 365, np.inf],
                      labels=["≤1y", "1–3y", "3–6y", "6–10y", "10y+"]).astype("str").fillna("Unknown")
    year = int(qa["as_of"][:4])
    m["cohort"] = "Unknown"
    for match, label in [(m.release_year.lt(year - 3), f"≤{year-4}"),
                         (m.release_year.between(year-3, year-1), f"{year-3}–{year-1}"),
                         (m.release_year.eq(year), f"{year} YTD")]:
        m.loc[match, "cohort"] = label
    m["scored"] = m.score.notna()
    by_genre = app_stats(m.groupby("genre", observed=True))
    by_genre["app_share"] = by_genre.apps / len(m)
    by_genre["floor_share"] = by_genre.install_floor / m.install_floor.sum()
    by_genre["rated_share"] = by_genre.rated / by_genre.apps
    by_genre["participation_median"] = m.groupby("genre").rating_participation.median()
    app_conc = pd.DataFrame.from_dict({g: concentration(s.install_floor) for g, s in m.groupby("genre")}, orient="index")
    dev_sums = m.groupby(["genre", "developer_key"], observed=True).install_floor.sum()
    dev_conc = pd.DataFrame.from_dict({g: concentration(s) for g, s in dev_sums.groupby(level=0)}, orient="index")
    by_genre = by_genre.join(app_conc.add_prefix("app_")).join(dev_conc.add_prefix("dev_"))
    by_genre["floor_share_ex_top_app"] = ((by_genre.install_floor - m.groupby("genre").install_floor.max()) /
                                          (m.install_floor.sum() - m.groupby("genre").install_floor.max().sum()))
    by_genre = by_genre.rename_axis("genre").sort_values("apps", ascending=False)
    mode = app_stats(m.groupby("mode")).reindex(MODES).dropna(subset=["apps"])
    mode["app_share"] = mode.apps / len(m)
    mode["floor_share"] = mode.install_floor / m.install_floor.sum()
    mode["free_share"] = mode.apps.where(mode.index.isin(MODES[:4])) / m.free.eq(True).sum()
    mode["scored_share"] = mode.rated / mode.apps

    axis_specs = {"genre_mode": ["genre", "mode"], "mode_band": ["mode", "band"],
                  "segment_mode": ["segment", "mode"], "cohort_mode": ["cohort", "mode"]}
    mix = {}
    for name, keys in axis_specs.items():
        counts = m.groupby(keys, observed=True).size().rename("apps").reset_index()
        counts["share"] = counts.apps / counts.groupby(keys[0]).apps.transform("sum")
        mix[name] = counts

    maint = app_stats(m.groupby("updated")).join(m.groupby("updated").maintenance_days.median().rename("median_days"))
    yearly = app_stats(m.groupby("release_year")).sort_index()
    rating_band = app_stats(m.groupby("band", observed=True)).reindex(BANDS)
    rating_band["visibility"] = rating_band.rated / rating_band.apps
    rating_band["rating_participation"] = m.groupby("band", observed=True).rating_participation.median()
    age = app_stats(m.groupby("aged")).reindex(["≤1y", "1–3y", "3–6y", "6–10y", "10y+", "Unknown"])
    seg = app_stats(m.groupby("segment")).join(m.groupby("segment").agg(
        ads=("contains_ads", "mean"), iap=("offers_iap", "mean"), free=("free", "mean")))
    ad_detail, qa["ad"] = compare_ad_scores(m)
    ad_iap, qa["ad_iap"] = compare_ad_scores(m, adjust_iap=True)

    paid = m.loc[m.price_usd_paid.notna()].copy()
    paid["price_bucket"] = pd.cut(paid.price_usd_paid, [0, 1, 3, 5, 10, np.inf],
                                  labels=["<$1", "$1–<$3", "$3–<$5", "$5–<$10", "$10+"], right=False)
    paid_prices = paid.groupby("genre").price_usd_paid.agg(
        n="count", median="median", q25=lambda s: s.quantile(.25), q75=lambda s: s.quantile(.75), max="max")
    paid_dist = paid.groupby("price_bucket", observed=False).size().rename("apps").to_frame()
    paid_dist["share"] = paid_dist.apps / len(paid) if len(paid) else 0
    qa["paid_usd"] = len(paid)
    qa["paid_price_median"] = float(paid.price_usd_paid.median()) if len(paid) else None
    qa["paid_price_q25"] = float(paid.price_usd_paid.quantile(.25)) if len(paid) else None
    qa["paid_price_q75"] = float(paid.price_usd_paid.quantile(.75)) if len(paid) else None
    qa["paid_ads"] = int((m.free.eq(False) & m.contains_ads.eq(True)).sum())
    qa["paid_iap"] = int((m.free.eq(False) & m.offers_iap.eq(True)).sum())
    qa["app_concentration"] = concentration(m.install_floor)
    qa["developer_concentration"] = concentration(m.groupby("developer_key").install_floor.sum())
    qa["developer_name_only_concentration"] = concentration(m.groupby("developer_name_key").install_floor.sum())
    qa["top1pct_apps"] = int(np.ceil(len(m) * .01))
    qa["top1pct_share"] = float(m.install_floor.nlargest(qa["top1pct_apps"]).sum() / m.install_floor.sum())
    qa["head10_share"] = float(m.install_floor.nlargest(10).sum() / m.install_floor.sum())
    qa["score_median"] = float(m.score.median())
    qa["install_sum"] = int(m.install_floor.sum())
    qa["median_floor"] = int(m.install_floor.median())
    qa["reach_1m"] = int(m.reach_1m.sum())
    qa["under_10k"] = int(m.band.eq(BANDS[0]).sum())
    qa["free_count"] = int(m.free.eq(True).sum())
    qa["multi_app_developers"] = int(m.groupby("developer_key").size().ge(2).sum())
    qa["developer_count"] = m.developer_key.nunique()
    qa["developer_count_name_only"] = m.developer_name_key.nunique()
    qa["by_genre_count"] = m.genre.nunique()
    qa["snapshot_year"] = year

    portfolio, cases, types = portfolios(m)
    opportunities = opportunity(m, by_genre, year)
    qa["opportunity_x"] = float(opportunities.reach_100k.median())
    qa["opportunity_y"] = float(opportunities.dev_cr4.median())
    qa["opportunity_y_app"] = float(opportunities.app_cr4.median())
    bands = m.groupby(["installs", "install_floor"], observed=True).size().rename("apps").reset_index().sort_values("install_floor")
    bands["app_share"] = bands.apps / len(m)
    bands["floor_share"] = bands.apps * bands.install_floor / qa["install_sum"]
    return m, {"missing_fields": missing, "install_bands": bands, "genre": by_genre, "mode": mode,
               "rating_band": rating_band, "maintenance": maint, "release_year": yearly, "age": age, "segment": seg,
               **mix, "ad_strata": ad_detail, "ad_strata_with_iap": ad_iap, "paid_price_genre": paid_prices,
               "paid_price_distribution": paid_dist, "portfolio_cases": cases, "portfolio_types": types,
               "opportunities": opportunities}, portfolio


def portfolios(m):
    groups = m.groupby("developer_key")
    dev = app_stats(groups)
    dev["developer"] = groups.developer.agg(lambda s: s.value_counts().index[0])
    dev["genres"] = groups.genre.nunique()
    dev["primary_genre"] = groups.genre.agg(lambda s: s.value_counts().index[0])
    group_genres = m.groupby(["developer_key", "genre"]).size()
    p = group_genres / group_genres.groupby(level=0).transform("sum")
    dev["entropy"] = (-p * np.log2(p)).groupby(level=0).sum()
    dev["dominant_genre_share"] = p.groupby(level=0).max()
    dev["effective_genres"] = 2 ** dev.entropy
    dev["top_app_share"] = groups.install_floor.max() / dev.install_floor
    dev["ads"] = groups.contains_ads.mean()
    dev["iap"] = groups.offers_iap.mean()
    dev["free"] = groups.free.mean()
    dev["breadth"] = np.select([dev.apps.lt(3), dev.dominant_genre_share.ge(.8),
                                dev.genres.ge(3) & dev.effective_genres.ge(2.5)],
                               ["<3 apps", "Specialist", "Diversified"], default="Intermediate")
    dev["dependency"] = np.select([dev.apps.lt(3), dev.top_app_share.ge(.7), dev.top_app_share.le(.4)],
                                   ["<3 apps", "Hit-dependent", "Balanced"], default="Intermediate")
    qualified = dev.loc[dev.apps.ge(3)]
    selected = {}
    for label, frame, order in [
        ("Install scale", dev, ["install_floor", "apps"]),
        ("Catalog size", dev, ["apps", "install_floor"]),
        ("Diversified", qualified.loc[qualified.breadth.eq("Diversified")], ["install_floor", "apps"]),
        ("Balanced", qualified.loc[qualified.dependency.eq("Balanced")], ["install_floor", "apps"])]:
        ranks = frame.sort_values(order, ascending=False, kind="stable")
        for key in ranks.index.difference(list(selected), sort=False)[:3]:
            selected[key] = label
    cases = dev.loc[list(selected)].copy()
    cases.insert(0, "selection", list(selected.values()))
    cases = cases.reset_index(drop=True)
    types = qualified.groupby(["breadth", "dependency"]).size().rename("developers").reset_index()
    types["share"] = types.developers / len(qualified) if len(qualified) else 0
    return dev, cases, types


def opportunity(m, by_genre, year):
    recent = m.loc[m.release_year.between(year - 3, year - 1)]
    o = app_stats(recent.groupby("genre")).join(by_genre[["app_cr4", "dev_cr4", "apps", "floor_share"]], rsuffix="_all")
    o = o.loc[o.apps.ge(100)].copy()
    o["priority"] = o.reach_100k.ge(o.reach_100k.median()) & o.dev_cr4.le(o.dev_cr4.median())
    o["priority_app_concentration"] = o.reach_100k.ge(o.reach_100k.median()) & o.app_cr4.le(o.app_cr4.median())
    o["robust_shortlist"] = o.priority & o.priority_app_concentration
    return o.sort_values(["robust_shortlist", "reach_100k"], ascending=False).rename_axis("genre")


def run_sql(m, tables, destination):
    query_paths = sorted((ROOT / "sql").glob("*.sql"))
    with sqlite3.connect(":memory:") as db:
        cols = ["app_id", "genre", "developer_key", "install_floor", "mode", "score", "free", "contains_ads",
                "offers_iap", "band", "release_year", "maintenance_days"]
        m[cols].to_sql("apps", db, index=False)
        queries = {}
        for path in query_paths:
            result = pd.read_sql_query(path.read_text(encoding="utf-8"), db)
            queries[path.stem] = result
            result.to_csv(destination / f"sql_{path.stem}.csv", index=False)
    genre = tables["genre"].reset_index().sort_values("genre")
    sql_genre = queries["01_market"].sort_values("genre")
    assert genre.genre.tolist() == sql_genre.genre.tolist()
    np.testing.assert_allclose(genre[["apps", "install_floor", "reach_100k"]], sql_genre[["apps", "install_floor", "reach_100k"]])
    competition = queries["02_competition"].sort_values("genre")
    np.testing.assert_allclose(genre[["app_hhi", "app_cr4", "app_cr10", "dev_hhi", "dev_cr4", "dev_cr10"]],
                               competition[["app_hhi", "app_cr4", "app_cr10", "dev_hhi", "dev_cr4", "dev_cr10"]])
    modes = queries["03_monetization"].groupby("mode").apps.sum().sort_index()
    np.testing.assert_allclose(tables["mode"].apps.sort_index(), modes)
    return len(query_paths)


def save_tables(tables, qa, destination):
    destination.mkdir(parents=True, exist_ok=True)
    for name, data in tables.items():
        data.to_csv(destination / f"{name}.csv", index=data.index.name is not None,
                    float_format="%.10g")
    (destination / "audit.json").write_text(json.dumps(qa, ensure_ascii=False, indent=2, default=float), encoding="utf-8")
