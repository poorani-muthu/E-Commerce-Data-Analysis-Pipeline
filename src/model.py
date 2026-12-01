"""Predict late delivery at the moment of purchase (time-based split)."""
import duckdb
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.inspection import permutation_importance
from sklearn.metrics import average_precision_score, roc_auc_score
from ingest import DB, ROOT

NUM = ["same_state", "n_items", "n_sellers", "gmv", "freight", "weight_g",
       "volume_cm3", "promised_days", "month", "weekday", "hour",
       "seller_prior_orders", "seller_prior_late_rate"]
CAT = ["customer_state", "seller_state", "category"]
CUTOFF = pd.Timestamp("2018-05-01")

def main():
    con = duckdb.connect(str(DB), read_only=True)
    df = con.execute("SELECT * FROM feat.order_delivery ORDER BY purchased_at, order_id").df()
    con.close()
    for c in CAT:
        df[c] = df[c].astype("category")
    X = df[NUM + CAT]
    y = df["is_late"].astype(int)
    # Train only on outcomes already known at the cutoff
    train = df["delivered_at"] < CUTOFF
    test = df["purchased_at"] >= CUTOFF

    model = HistGradientBoostingClassifier(
        categorical_features="from_dtype", learning_rate=0.03, max_iter=200,
        max_leaf_nodes=15, min_samples_leaf=200, l2_regularization=1.0,
        early_stopping=False, random_state=42)
    model.fit(X[train], y[train])
    p = model.predict_proba(X[test])[:, 1]

    top = pd.Series(p).rank(ascending=False, method="first") <= int(0.1 * test.sum())
    metrics = {
        "train_orders": int(train.sum()), "test_orders": int(test.sum()),
        "test_late_rate": float(y[test].mean()),
        "roc_auc": roc_auc_score(y[test], p),
        "avg_precision": average_precision_score(y[test], p),
        "late_rate_top_10pct": float(y[test].to_numpy()[top.to_numpy()].mean()),
    }
    pd.Series(metrics).to_csv(ROOT / "outputs/model_metrics.csv", header=["value"])
    imp = permutation_importance(model, X[test], y[test], scoring="roc_auc",
                                 n_repeats=5, random_state=42)
    ranking = pd.DataFrame({"feature": X.columns, "auc_drop": imp.importances_mean})
    ranking.sort_values("auc_drop", ascending=False).to_csv(
        ROOT / "outputs/model_importance.csv", index=False)
    scored = df.loc[test, ["order_id", "is_late"]].assign(late_risk=p)
    scored.to_csv(ROOT / "outputs/model_scores.csv", index=False)
    for k, v in metrics.items():
        print(f"{k}: {v:.4f}" if isinstance(v, float) else f"{k}: {v:,}")
    print(ranking.sort_values("auc_drop", ascending=False).head(8).to_string(index=False))

if __name__ == "__main__":
    main()
