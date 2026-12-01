"""Daily order forecast, 28 days ahead, with a rolling-origin backtest."""
import duckdb
import numpy as np
import pandas as pd
from statsmodels.tsa.holtwinters import ExponentialSmoothing
from ingest import DB, ROOT

H, FOLDS = 28, 6

def load():
    con = duckdb.connect(str(DB), read_only=True)
    df = con.execute("""
        SELECT CAST(purchased_at AS DATE) AS day, COUNT(*) AS orders
        FROM mart.fact_orders
        WHERE order_status NOT IN ('canceled', 'unavailable')
          AND purchased_at >= '2017-01-01' AND purchased_at < '2018-08-23'
        GROUP BY 1 ORDER BY 1""").df()
    con.close()
    # the extract thins out after 22 Aug 2018, so later days are excluded
    return df.set_index("day")["orders"].asfreq("D", fill_value=0).astype(float)

def last_week(y):
    return np.tile(y.to_numpy()[-7:], H // 7)

def avg_4_weeks(y):
    return np.tile(y.to_numpy()[-28:].reshape(4, 7).mean(axis=0), H // 7)

def holt_winters(y):
    fit = ExponentialSmoothing(y.iloc[-180:], trend="add", damped_trend=True,
                               seasonal="add", seasonal_periods=7,
                               initialization_method="estimated").fit()
    return np.clip(fit.forecast(H).to_numpy(), 0, None)

MODELS = {"last_week": last_week, "avg_4_weeks": avg_4_weeks, "holt_winters": holt_winters}

def main():
    y = load()
    rows = []
    for fold in range(FOLDS, 0, -1):
        cut = len(y) - fold * H
        train, test = y.iloc[:cut], y.iloc[cut:cut + H].to_numpy()
        for name, fn in MODELS.items():
            err = np.abs(fn(train) - test)
            rows.append({"model": name, "test_from": y.index[cut].date(),
                         "mape": float(np.mean(err / np.maximum(test, 1))),
                         "wape": float(err.sum() / test.sum())})
    bt = pd.DataFrame(rows)
    score = bt.groupby("model")[["mape", "wape"]].mean().sort_values("wape")
    bt.to_csv(ROOT / "outputs/forecast_backtest.csv", index=False)
    score.to_csv(ROOT / "outputs/forecast_scores.csv")
    best = score.index[0]
    future = pd.DataFrame({"day": pd.date_range(y.index[-1] + pd.Timedelta(days=1), periods=H),
                           "forecast_orders": MODELS[best](y).round(0)})
    future.to_csv(ROOT / "outputs/forecast_next_28_days.csv", index=False)
    print(score.round(4).to_string(), f"\nchosen: {best}")
    print(bt.pivot(index="test_from", columns="model", values="wape").round(3).to_string())

if __name__ == "__main__":
    main()
