# AIBA.SI v0.4 — Price forecast update

## Update the existing GitHub repository (do not create a new one)
1. Export any important research archive first; free Render storage can reset on redeploy.
2. Extract the update ZIP. Open your existing private AIBA.SI repository, branch `main`.
3. Click Add file > Upload files. Drag the **contents** of the extracted folder (aiba, static, tests, verification and UPDATE_04.md) into the upload box, not the enclosing folder. Confirm paths like `aiba/price_model.py` and `static/app.js`. Existing paths must be replaced, not nested.
4. Commit changes. Existing Dockerfile, requirements, render.yaml and access token are unchanged. If auto-deploy is enabled, Render builds the commit. Otherwise choose Manual Deploy > Deploy latest commit in your existing service. Do not create another service.
5. When Live, reload the website (refresh if old UI persists). Run a fresh research report; historical saved reports lack the new price models. No change to the service URL is needed.
6. If deployment fails, consult the build logs and roll back to the prior successful commit/deploy if needed.

## What is included
- 1/2/3/5/30 completed-session adjusted closing price forecast, return estimate, approximate empirical 80% range and hypothetical whole-share net profit/loss at editable capital (default INR 2,000).
- Uses all available usable aligned daily observations, with time-ordered model selection, purging of future-label overlap, separate historical holdout, then refitting on known outcomes. Up to available history; not a guaranteed 30 years. Compares ridge, histogram gradient boosting, unchanged-price and historical-mean benchmarks. Separate next-open-to-close probability model remains.
- Reports held-out MAE/RMSE, historical direction accuracy, interval coverage and training/evaluation counts. The price gate requires both error metrics to beat unchanged price, sufficient samples, interval coverage and non-stale data. Not statistical proof of trading profitability. No guaranteed accuracy; unverified estimates are for research only.
- Data coverage remains incomplete: live government policy, point-in-time fundamentals, ownership and news not integrated into forecast features. Historical event studies remain separate. Full investment verdict remains blocked. Yahoo historical feed or manually imported adjusted OHLCV data; no live quote or intraday forecast. No real data bundled. Latest adjusted close is not necessarily today's tradable quote. Whole-share cash calculation is hypothetical close-to-close, not the probability model's next-open entry.

## Verification
23 automated tests passed using synthetic fixtures; desktop (1440x900) and mobile (390x844) browser tests passed with synthetic data, including price cards and capital calculator. JavaScript syntax check passed. Real-market prediction accuracy, live Yahoo downloads, actual Render resource usage and physical-device testing are not verified. The extra modeling may slow free hosting. No claim of high real-world accuracy.
