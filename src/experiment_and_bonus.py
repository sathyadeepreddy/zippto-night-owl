from pathlib import Path
import json
import os

import duckdb
import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/processed"
SQL = ROOT / "sql"
SEED = 20261221
REPS = 10000
Z = stats.norm.ppf(0.975)
ARMS = ["control", "free_delivery"]


def panel(db):
    data = db.execute((SQL / "04_experiment.sql").read_text()).df()
    users = db.sql("from users order by buyer").df()
    assert not users.buyer.duplicated().any()
    fields = [
        "trips",
        "gross",
        "refunds",
        "discounts",
        "fees",
        "variable",
        "allocated",
        "timely",
    ]
    frames = {}
    for (night, w), grp in data.groupby(["night", "wk"], sort=False):
        assert np.array_equal(grp.buyer, users.buyer)
        df = grp[fields].reset_index(drop=True).astype(float)
        df["cm"] = df.variable - df.allocated
        df["net"] = df.gross - df.refunds
        df["converted"] = (df.trips > 0).astype(float)
        frames[night, w] = df
    return users, frames


def total(frames, night, weeks):
    df = sum(frames[night, w] for w in weeks)
    df["converted"] = (df.trips > 0).astype(float)
    return df


def effect(group, y, den=None, kind="mean", scale=1):
    y = np.asarray(y, float) * scale
    g = np.asarray(group, bool)
    denominator = np.ones(len(y)) if den is None else np.asarray(den, float)
    estimates = []
    variances = []
    sizes = []
    sd = []
    for mask in (~g, g):
        x = y[mask]
        w = denominator[mask]
        theta = x.sum() / w.sum()
        # Ratio influence is summed within buyer before estimating variance.
        residual = (x - theta * w) / w.mean()
        estimates.append(theta)
        sizes.append(len(x))
        sd.append(residual.std(ddof=1))
        variances.append(sd[-1] ** 2 / len(x))
    c, f = estimates
    vc, vf = variances
    nc, nf = sizes
    diff = f - c
    se = np.sqrt(vc + vf)
    critical = Z
    method = "cluster delta"
    if se < 1e-12:
        p = None
        method = "fixed by policy"
    elif kind == "binary":
        pooled = y.mean() / scale
        pooled_se = scale * np.sqrt(pooled * (1 - pooled) * (1 / nc + 1 / nf))
        p = 2 * stats.norm.sf(abs(diff / pooled_se))
        method = "two-proportion z"
    elif den is None:
        df = (vc + vf) ** 2 / (vc**2 / (nc - 1) + vf**2 / (nf - 1))
        critical = stats.t.ppf(0.975, df)
        p = 2 * stats.t.sf(abs(diff / se), df)
        method = "Welch"
    else:
        p = 2 * stats.norm.sf(abs(diff / se))
    rel = lo = hi = None
    if abs(c) > critical * np.sqrt(vc):
        rel = 100 * diff / abs(c)
        width = 100 * critical * np.sqrt(vf / c**2 + f**2 * vc / c**4)
        lo, hi = rel - width, rel + width
    return dict(
        control=c,
        free=f,
        delta=diff,
        low=diff - critical * se,
        high=diff + critical * se,
        lift=rel,
        lift_low=lo,
        lift_high=hi,
        p=p,
        test=method,
        se=se,
        smd=diff / np.sqrt(np.mean(np.square(sd))) if se > 1e-12 else None,
        mde=(Z + stats.norm.ppf(0.8)) * se,
        n_control=nc,
        n_free=nf,
    )


def compare(g, x):
    results = {"conversion_pct": effect(g, x.converted, kind="binary", scale=100)}
    for k in ["trips", "gross", "variable", "cm"]:
        results[k] = effect(g, x[k])
    for number, den, label, scale in [
        ("trips", "converted", "per_buyer", 1),
        ("gross", "trips", "aov", 1),
        ("net", "trips", "net_aov", 1),
        ("discounts", "trips", "discount", 1),
        ("fees", "trips", "fee", 1),
        ("variable", "trips", "variable_order", 1),
        ("cm", "trips", "cm_order", 1),
        ("refunds", "gross", "refund_pct", 100),
        ("timely", "trips", "on_time_pct", 100),
    ]:
        results[label] = effect(g, x[number], x[den], scale=scale)
    return results


def bootstrap(g, df):
    rng = np.random.default_rng(SEED)
    values = []
    for mask in (~g, g):
        arr = df.loc[mask].to_numpy(float)
        means = np.empty((REPS, arr.shape[1]))
        for start in range(0, REPS, 50):
            idx = rng.integers(len(arr), size=(50, len(arr)), dtype=np.int32)
            for j, col in enumerate(arr.T):
                means[start : start + 50, j] = col[idx].mean(axis=1)
        values.append(means)
    c, f = values
    diff = f - c
    ci = np.quantile(diff, [0.025, 0.975], axis=0)
    lift = np.quantile(100 * diff / abs(c), [0.025, 0.975], axis=0)
    return {
        k: dict(low=ci[0, j], high=ci[1, j], lift_low=lift[0, j], lift_high=lift[1, j])
        for j, k in enumerate(df.columns)
    }


def balance(u, g, pre):
    chi, p = stats.chisquare([g.sum(), (~g).sum()])
    city_chi, pc, df, _ = stats.chi2_contingency(pd.crosstab(u.city, g))
    metrics = {
        k: value
        for k, value in compare(g, pre).items()
        if k in ("trips", "gross", "conversion_pct", "aov", "refund_pct", "on_time_pct")
    }
    metrics["tenure_days"] = effect(g, u.tenure)
    for city in sorted(u.city.unique()):
        metrics[city] = effect(g, u.city == city, kind="binary", scale=100)
    # Customer influence vectors preserve covariance between the three ratios and levels.
    base = pd.concat(
        [
            pd.get_dummies(u.city, drop_first=True, dtype=float),
            u.tenure,
            pre[["converted", "trips", "gross"]],
        ],
        axis=1,
    )
    means = []
    covs = []
    for m in (~g, g):
        x = pre[m]
        parts = [base[m].to_numpy()]
        mu = list(base[m].mean())
        for y, w in [(x.gross, x.trips), (x.refunds, x.gross), (x.timely, x.trips)]:
            theta = y.sum() / w.sum()
            parts.append((y - theta * w) / w.mean())
            mu.append(theta)
        means.append(np.asarray(mu))
        covs.append(np.cov(np.column_stack(parts), rowvar=False) / len(x))
    delta = means[1] - means[0]
    cov = sum(covs)
    scaled = cov / np.outer(np.sqrt(cov.diagonal()), np.sqrt(cov.diagonal()))
    z = delta / np.sqrt(cov.diagonal())
    rank = int(np.linalg.matrix_rank(scaled))
    wald = z @ np.linalg.pinv(scaled) @ z
    return dict(
        srm=[chi, p],
        city=[city_chi, pc, df],
        metrics=metrics,
        omnibus=dict(chi2=wald, df=rank, p=stats.chi2.sf(wald, rank)),
    )


def bridge(g, x):
    nf = g.sum()
    baseline = x.trips[~g].mean() * nf
    extra = x.trips[g].sum() - baseline
    rows = {}
    for name, factor in [("base", 0), ("net", 0.22), ("full", 1)]:
        v = x.variable - factor * x.refunds
        free = v[g].sum() / x.trips[g].sum()
        paid = v[~g].sum() / x.trips[~g].sum()
        mix = baseline * (free - (paid - 25))
        impact = v[g].sum() - nf * v[~g].mean()
        assert abs(impact - (extra * free - 25 * baseline + mix)) < 1e-6
        rows[name] = dict(
            baseline=baseline,
            extra=extra,
            unit=free,
            incremental=extra * free,
            fee=-25 * baseline,
            mix=mix,
            impact=impact,
            per_user=effect(g, v),
        )
    return rows


def trend(g, matrix):
    # In a balanced panel the interaction equals the difference in buyer slopes.
    t = np.arange(8) - 3.5
    return effect(g, matrix @ t / (t @ t))


def segments(u, g, pre, x):
    tiers = {
        "city": u.city,
        "tenure": pd.cut(
            u.tenure, [0, 180, 365, np.inf], labels=["≤180", "181–365", "366+"]
        ),
        "prior_trips": pd.cut(
            pre.trips, [-1, 0, 3, 7, np.inf], labels=["0", "1–3", "4–7", "8+"]
        ),
    }
    records = []
    tests = []
    for name, tier in tiers.items():
        for key in ["trips", "variable", "conversion_pct"]:
            cells = []
            for label in sorted(tier.unique()):
                m = tier == label
                e = (
                    effect(g[m], x.converted[m], kind="binary", scale=100)
                    if key == "conversion_pct"
                    else effect(g[m], x[key][m])
                )
                records.append(dict(segment=name, level=label, metric=key, **e))
                cells.append(e)
            # Equal-effect Wald test for disjoint subgroup contrasts.
            estimates = np.array([c["delta"] for c in cells])
            weights = 1 / np.square([c["se"] for c in cells])
            stat = np.sum(
                weights * (estimates - np.average(estimates, weights=weights)) ** 2
            )
            tests.append(
                dict(
                    segment=name,
                    metric=key,
                    chi2=stat,
                    df=len(cells) - 1,
                    p=stats.chi2.sf(stat, len(cells) - 1),
                )
            )
    for family in [records, tests]:
        for row, q in zip(
            family, stats.false_discovery_control([r["p"] for r in family])
        ):
            row["q"] = q
    return records, tests


def halo(g, pre, post, x, days):
    rows = []
    for source, mask in [("assignment", g), ("self_selected", x.trips > 0)]:
        for k in ["trips", "gross", "variable"]:
            for window, values in [
                ("pre", pre[k]),
                ("post", post[k]),
                ("change", post[k] - pre[k]),
            ]:
                rows.append(
                    dict(source=source, metric=k, window=window, **effect(mask, values))
                )
    history = np.column_stack([d.trips for d in days])
    diff = history[g].mean(0) - history[~g].mean(0)
    cov = np.cov(history[g].T) / g.sum() + np.cov(history[~g].T) / (~g).sum()
    contrasts = np.diff(np.eye(8), axis=0)
    z = contrasts @ diff
    wald = z @ np.linalg.solve(contrasts @ cov @ contrasts.T, z)
    return pd.DataFrame(rows), dict(
        slope=trend(g, history),
        joint_chi2=wald,
        joint_p=stats.chi2.sf(wald, 7),
        pre_weeks=[effect(g, d.trips) for d in days],
    )


def adjusted(g, u, pre, x, day):
    city = pd.get_dummies(u.city, drop_first=True, dtype=float)
    design = np.column_stack(
        [np.ones(len(u)), g, u.tenure, city, pre.converted, pre.trips, pre.gross]
    )
    projection = np.linalg.pinv(design)
    leverage = np.einsum("ij,ji->i", design, projection)
    estimates = {}
    for key, y in dict(
        orders=x.trips,
        conversion=x.converted * 100,
        night=x.variable,
        day=day.variable,
        combined=x.variable + day.variable,
    ).items():
        b = projection @ y.to_numpy()
        corrected = (y.to_numpy() - design @ b) / (1 - leverage)
        se = np.linalg.norm(projection[1] * corrected)
        estimates[key] = dict(
            delta=b[1],
            low=b[1] - Z * se,
            high=b[1] + Z * se,
            p=2 * stats.norm.sf(abs(b[1] / se)),
        )
    return estimates


def experiment(db):
    u, frames = panel(db)
    g = u.arm.eq("free_delivery")
    pre = total(frames, False, range(-7, 1))
    day = total(frames, False, range(1, 9))
    x = total(frames, True, range(1, 9))
    results = compare(g, x)
    results["all_variable"] = effect(g, x.variable + day.variable)
    results["all_allocated"] = effect(g, x.cm + day.cm)
    results["all_net_variable"] = effect(
        g, x.variable + day.variable - 0.22 * (x.refunds + day.refunds)
    )
    results["all_full_variable"] = effect(
        g, x.variable + day.variable - x.refunds - day.refunds
    )
    weekly = []
    history = []
    for w in range(1, 9):
        y = frames[True, w]
        history.append(y.trips)
        for k, res in compare(g, y).items():
            if k in ["trips", "aov", "conversion_pct", "variable"]:
                weekly.append(dict(week=w, calendar_week=w + 8, metric=k, **res))
    early = total(frames, True, [1, 2]).trips > 0
    retained = total(frames, True, range(5, 9)).trips > 0
    retention = effect(g[early], retained[early], kind="binary", scale=100)
    retention["buyers"] = [int((early & retained & mask).sum()) for mask in (~g, g)]
    hetero, tests = segments(u, g, pre, x)
    halo_rows, baseline = halo(g, pre, day, x, [frames[False, w] for w in range(-7, 1)])
    halo_rows.to_parquet(OUT / "halo_summary.parquet", index=False)
    pd.DataFrame(weekly).to_parquet(OUT / "weekly_experiment.parquet", index=False)
    skew = {}
    for k in ["trips", "variable", "cm"]:
        cap = x[k].quantile([0.01, 0.99]).values
        skew[k] = {
            "control": x.loc[~g, k].quantile([0.5, 0.95, 0.99, 1]).tolist(),
            "free": x.loc[g, k].quantile([0.5, 0.95, 0.99, 1]).tolist(),
            "caps": cap.tolist(),
            "winsor": effect(g, x[k].clip(*cap)),
        }
    splits = db.sql(
        """select arm,hr,if(isodow(service_date)>5,'Weekend','Weekday') as day_type,
        count(*) as trips,avg(variable_cm) as variable_order,avg(cm) as cm_order,
        avg(net_cm) as net_cm_order,avg(full_cm) as full_cm_order
        from orders where night group by all order by arm,hr,day_type"""
    ).df()
    boot = bootstrap(
        g,
        x[["trips", "gross", "variable", "cm"]].assign(
            all_variable=x.variable + day.variable,
            all_allocated=x.cm + day.cm,
            net_variable=x.variable - 0.22 * x.refunds,
            day_trips=day.trips,
            day_variable=day.variable,
        ),
    )
    return dict(
        adjusted=adjusted(g, u, pre, x, day),
        balance=balance(u, g, pre),
        outcomes=results,
        skew=skew,
        bridge=bridge(g, x),
        late_bridges={
            key: dict(bridge=bridge(g, y), frequency=effect(g, y.trips))
            for key, y in [
                ("W5–W8", total(frames, True, range(5, 9))),
                ("W8", frames[True, 8]),
            ]
        },
        bootstrap=boot,
        trend=trend(g, np.column_stack(history)),
        retention=retention,
        subgroups=hetero,
        interactions=tests,
        splits=splits.to_dict("records"),
        pretrend=baseline,
        seed=SEED,
        resamples=REPS,
    )


def save(result):
    (OUT / "experiment_summary.json").write_text(
        json.dumps(result, indent=2, allow_nan=False, default=lambda x: x.item()) + "\n"
    )


if __name__ == "__main__":
    os.chdir(ROOT)
    with duckdb.connect(str(OUT / "night_owl.duckdb"), read_only=True) as db:
        from forecast import forecast

        result = experiment(db)
        result["forecast"] = forecast(db)
        save(result)
