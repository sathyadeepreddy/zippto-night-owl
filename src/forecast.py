from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import norm

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/processed"
MODELS = ["seasonal", "mean7", "ridge", "damped"]


def history(db):
    q = (ROOT / "sql/05_halo_and_backtest_checks.sql").read_text().split(";")[1]
    d = db.execute(q).df()
    return (
        d.pivot(index="service_date", columns="city", values="trips")
        .sort_index()
        .astype(float)
    )


def predict(y, h, model):
    n = len(y)
    if model == "seasonal":
        return np.resize(y[-7:], h)
    if model == "mean7":
        return np.repeat(y[-7:].mean(), h)
    if model == "ridge":
        t = np.arange(n + h)
        trend = (t - n + 1) / 7
        trend[n:] = np.cumsum(0.80 ** np.arange(1, h + 1)) / 7
        x = np.column_stack([np.ones(n + h), trend, np.eye(7)[t % 7]])
        b = np.linalg.solve(x[:n].T @ x[:n] + np.diag([0, 12] + [5] * 7), x[:n].T @ y)
        return np.maximum(0, x[n:] @ b)
    if model != "damped":
        raise ValueError(model)
    level = y[:7].mean()
    slope = 0.0
    season = y[:7] - level
    for i, obs in enumerate(y[7:], 7):
        old = level
        level = 0.24 * (obs - season[i % 7]) + 0.76 * (old + 0.82 * slope)
        slope = 0.08 * (level - old) + 0.92 * 0.82 * slope
        season[i % 7] = 0.23 * (obs - level) + 0.77 * season[i % 7]
    return np.maximum(
        0,
        level
        + slope * np.cumsum(0.82 ** np.arange(1, h + 1))
        + season[np.arange(n, n + h) % 7],
    )


def scores(actual, predicted):
    err = actual - predicted
    return dict(
        mae=np.abs(err).mean(),
        rmse=np.sqrt((err**2).mean()),
        wape=100 * np.abs(err).sum() / actual.sum(),
        mape=100 * np.mean(np.abs(err[actual > 0]) / actual[actual > 0]),
    )


def backtest(hist):
    records = []
    for end in [35, 42, 49]:
        train = hist.iloc[:end]
        test = hist.iloc[end : end + 7]
        for model in MODELS:
            for city in hist:
                forecast = predict(train[city].values, 7, model)
                for date, actual, estimate in zip(test.index, test[city], forecast):
                    records.append(
                        [city, model, train.index[-1], date, actual, estimate]
                    )
    frame = pd.DataFrame(
        records, columns=["city", "model", "origin", "date", "actual", "prediction"]
    )
    grid = []
    for (city, model), g in frame.groupby(["city", "model"]):
        grid.append(
            dict(city=city, model=model, **scores(g.actual.values, g.prediction.values))
        )
    table = pd.DataFrame(grid)
    best = (
        table.sort_values(["wape", "model"])
        .drop_duplicates("city")
        .set_index("city")
        .model.to_dict()
    )
    frame["selected"] = frame.model.eq(frame.city.map(best))
    totals = frame[frame.selected].groupby("date")[["actual", "prediction"]].sum()
    grid.append(
        dict(
            city="Network",
            model="bottom-up",
            **scores(totals.actual.values, totals.prediction.values),
        )
    )
    return frame, grid, best


def predict_all(train, h, best):
    return np.column_stack([predict(train[k].values, h, best[k]) for k in train])


def with_network(arr):
    return np.concatenate([arr, arr.sum(axis=-1, keepdims=True)], axis=-1)


def residuals(hist, best):
    # Keep simultaneous city errors together when summing over the network.
    result = []
    for end in range(14, len(hist)):
        horizon = min(28, len(hist) - end)
        fit = predict_all(hist.iloc[:end], horizon, best)
        result.append(hist.iloc[end : end + horizon].values - fit)
    return result


def interval(errors, coverage):
    # Overlapping forecast errors are not independent draws for a t interval.
    return norm.ppf((1 + coverage) / 2) * np.sqrt(np.mean(np.square(errors), axis=0))


def assumptions(db, hist):
    data = db.sql("from breakeven").df().set_index(["city", "regime"])

    def get(regime, field):
        return data.xs(regime, level="regime").loc[hist.columns, field].to_numpy()

    return dict(
        current=get("Observed", "variable_per_order"),
        paid=get("control", "variable_per_order"),
        ratio=get("control", "projected_density")
        / get("Observed", "projected_density"),
        target=get("Observed", "minimum_orders"),
        paid_target=get("control", "minimum_orders"),
        free_target=get("free_delivery", "minimum_orders"),
    )


def forecast(db):
    hist = history(db)
    assert hist.shape == (56, 4) and not hist.isna().any().any()
    frame, grid, best = backtest(hist)
    frame.to_parquet(OUT / "forecast_backtest.parquet", index=False)
    paths = residuals(hist, best)
    dates = pd.date_range(hist.index.max() + pd.Timedelta(days=1), periods=28)
    point = predict_all(hist, 28, best)
    a = assumptions(db, hist)
    labels = [*hist.columns, "Network"]
    for size, frequency in [(1, "daily"), (7, "weekly"), (28, "period")]:
        records = []
        for i in range(0, 28, size):
            start = (i // 7) * 7
            # Pool daily errors within a lead week. For totals use intact windows.
            if size == 1:
                errors = np.vstack(
                    [x[start : start + 7] for x in paths if len(x) >= start + 7]
                )
            else:
                errors = np.array(
                    [x[i : i + size].sum(axis=0) for x in paths if len(x) >= i + size]
                )
            volume = point[i : i + size].sum(axis=0)
            paid = volume * a["ratio"]
            fixed = 4 * size * 2300
            current_cm = volume * a["current"] - fixed
            paid_cm = paid * a["paid"] - fixed
            estimates = {
                "orders": (volume, errors),
                "paid_orders": (paid, errors * a["ratio"]),
                "cm": (current_cm, errors * a["current"]),
                "paid_cm": (paid_cm, errors * a["ratio"] * a["paid"]),
            }
            rows = pd.DataFrame(
                {
                    "city": labels,
                    "date": dates[i],
                    "end": dates[i + size - 1],
                    "week": i // 7 + 1,
                    "calibration_n": len(errors),
                    "model": [*[best[k] for k in hist], "bottom-up"],
                }
            )
            for name, (value, err) in estimates.items():
                rows[name] = with_network(value)
                for level in [80, 95]:
                    radius = interval(with_network(err), level / 100)
                    if size == 28:
                        rows[f"{name}_empirical_radius{level}"] = np.quantile(
                            np.abs(with_network(err)),
                            level / 100,
                            axis=0,
                            method="higher",
                        )
                    lower = rows[name] - radius
                    rows[f"{name}_low{level}"] = (
                        lower.clip(lower=0) if "orders" in name else lower
                    )
                    rows[f"{name}_high{level}"] = rows[name] + radius
            stores = np.array([4, 4, 4, 4, 16])
            rows["density"] = rows.orders / (size * stores)
            rows["paid_density"] = rows.paid_orders / (size * stores)
            for k in ["target", "paid_target", "free_target"]:
                rows[k] = np.r_[a[k], np.nan]
            records.append(rows)
        pd.concat(records, ignore_index=True).to_parquet(
            OUT / f"forecast_{frequency}.parquet", index=False
        )
    return dict(scores=grid, models=best)
