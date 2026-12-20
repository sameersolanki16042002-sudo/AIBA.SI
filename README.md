# AIBA.SI — cloud-ready engineering release 0.3

Personal Indian equity research terminal. This is a working research foundation, not the completed institutional-grade system or a validated investment adviser. No bundled market data, no simulated values in the normal application, no order execution.

## Independent mobile and laptop use
See **CLOUD_SETUP.md** first. This release includes cloud deployment files and an installable PWA. It requires a one-time deployment to an authorized cloud account. No live URL or native APK is provided.

## Windows installation
1. Install 64-bit Python 3.12 from https://www.python.org/downloads/ (enable the Python launcher and Add Python to PATH). Windows 10/11 recommended.
2. Extract the entire ZIP to a normal writable folder, e.g. Documents\AIBA.SI. Do not run the batch files inside the ZIP.
3. Double-click SETUP.bat. It creates a private virtual environment, installs dependencies from PyPI and runs automated tests. Internet required. If setup fails, copy the exact error; do not ignore it.
4. Double-click START_LAPTOP.bat. Open http://127.0.0.1:8765 in Chrome or Edge if it doesn't open automatically. Keep the terminal window open.
5. Enter Reliance, Infosys, HDFC Bank or an explicit ticker (RELIANCE.NS, 500325.BO). Unknown company names may require the ticker. One stock per report.

## Android / phone access
Close the laptop-only server first (Ctrl+C in its terminal). Double-click START_PHONE.bat on the laptop. Connect both devices to the same trusted private Wi-Fi; the laptop stays powered on. Allow Python through Windows Firewall on private networks only if prompted. In the phone browser enter the exact Phone URL printed in the terminal, tap Access code and enter the printed code. Enter the code on the laptop browser too if necessary. The same app and stored reports are used on both screens. Chrome > menu > Add to Home screen may provide a shortcut; this is not a native APK or offline PWA. The local HTTP connection is unencrypted; never expose this server to the public internet or use it on an untrusted network. The code changes each server restart. For independent mobile use, use the cloud deployment guide below; the LAN mode is only an optional local fallback.

## Data and forecasts
- Provider attempts maximum available adjusted daily OHLCV from Yahoo Finance through yfinance, intended for personal research; internet required. Provider availability, history and terms vary. No exchange-authorized feed or guaranteed 30-year coverage. Last adjusted close is not a live tradable quote. Today's session is excluded conservatively. Cached provider data are reused up to six hours unless refresh is selected; unavailable refresh may return cached data with a warning.
- Data Vault imports source-attributed CSV with date, open, high, low, close, volume. Corporate-action adjustment is explicitly declared by uploader, not independently audited. Import Nifty benchmark ^NSEI as well. Imported data persist until replaced manually. A sector proxy mapping for common stocks is provided, not a verified point-in-time index membership list.
- Forecast predicts positive net adjusted return from next open to horizon close, after a user-defined round-trip cost (default 30 bps; not exact Indian taxes/brokerage). No fabricated outputs if observations or benchmark are missing. Technical features and historical benchmark are used, not news/policy/fundamental features.
- Chronological training/validation, gap equal to horizon, OOF sigmoid calibration, final 20% holdout, base-rate Brier score, non-overlapping selected trade counts and historical return percentiles. Forecast is an estimate, not validated alpha. Overlapping targets reduce effective sample size; no statistical significance or uncertainty interval for probability currently. Holdout is not used to tune the model. No real-market performance claim has been established.
- Historical policy event anchors are a small manually specified list; actual price reactions are calculated when data are available. These are descriptive, not causal attribution. Source links for some events are primary portal homepages rather than archived releases.
- Reports stored locally in data/research.sqlite3. Cache in data/*.csv and *.json. Back up this folder. No automated forecast settlement yet.

## Deliberate release gate
The comprehensive investment verdict always remains INSUFFICIENT EVIDENCE in this release because point-in-time statements, news, current policy, filings, ownership and macroeconomic series are not integrated. This is by design. The price-based probability and risk report may still be useful for research. Chat is a structured command interface, not an LLM or a multi-agent system yet.

## Remaining engineering milestones
1. Verify live provider on target devices; obtain exchange-licensed historical data, delisted security master and corporate actions; reconcile missing sessions and build point-in-time storage.
2. Ingest official RBI, PIB, Budget, SEBI, exchange filings and corporate statements with publication timestamps; historical policy event registry and sector exposures; news and institutional flows. No scraping that violates source terms.
3. Integrate point-in-time features into predictive models; compare econometric models, uncertainty quantification, regime tests and alternative baselines; avoid survivorship bias and revise corporate-action handling.
4. Independent untouched real-market evaluation across historical regimes and companies, costs and execution constraints, paper trading and recorded forecast settlement. Publish calibration, drawdown, and benchmark results; only then consider enabling verdicts. Review SEBI rules before distribution or providing recommendations to others.
5. Evidence-grounded conversational orchestration, portfolio stress tests, production authentication, HTTPS hosting and remote mobile access if desired.

## Development
Python FastAPI backend, responsive HTML/CSS/JS client, SQLite, pandas, scikit-learn. No paid LLM API required for current build. Run `python -m pytest -q` from this folder after installing requirements. Tests use synthetic data strictly in temporary test fixtures; no synthetic datasets are included in the app. See TEST_REPORT.md.
