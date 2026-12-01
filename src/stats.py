"""What moves the review score? Correlation, regression and a confidence interval."""
import duckdb
import numpy as np
import statsmodels.formula.api as smf
from ingest import DB, ROOT

def main():
    con = duckdb.connect(str(DB), read_only=True)
    df = con.execute("""
        SELECT review_score, is_late, delivery_days, n_items, n_sellers,
               gmv, freight / gmv AS freight_ratio,
               CAST(review_score <= 2 AS INT) AS bad_review
        FROM mart.fact_orders
        WHERE order_status = 'delivered' AND review_score IS NOT NULL
          AND is_late IS NOT NULL
        ORDER BY order_id""").df()
    con.close()
    corr = df.drop(columns="bad_review").corr(method="spearman")
    corr.to_csv(ROOT / "outputs/correlation.csv")
    print(corr["review_score"].round(3).to_string())

    fit = smf.logit("bad_review ~ is_late + delivery_days + n_items + n_sellers "
                    "+ freight_ratio", data=df).fit(disp=False)
    odds = np.exp(fit.params).to_frame("odds_ratio").join(np.exp(fit.conf_int()))
    odds.columns = ["odds_ratio", "low95", "high95"]
    odds.to_csv(ROOT / "outputs/bad_review_odds.csv")
    print(odds.round(3).to_string())

    a, b = df.loc[df.is_late == 1, "bad_review"], df.loc[df.is_late == 0, "bad_review"]
    diff = a.mean() - b.mean()
    se = np.sqrt(a.mean()*(1-a.mean())/len(a) + b.mean()*(1-b.mean())/len(b))
    print(f"bad-review gap late vs on time: {diff:.1%} "
          f"(95% CI {diff-1.96*se:.1%} to {diff+1.96*se:.1%})")

if __name__ == "__main__":
    main()
