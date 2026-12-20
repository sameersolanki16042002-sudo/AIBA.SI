# Release verification

- 10 Python tests: passed in the build environment. Includes ticker resolution, duplicate dates, invalid OHLC, feature causality, trade-label alignment, model outputs, low-data abstention, historical event math, import/research/archive API, access code enforcement.
- JavaScript syntax: `node --check static/app.js` passed.
- Chromium layout / interaction check: 1440x900 and 390x844 passed. Tested research rendering, charts, archive reopening, no horizontal page overflow and no JS exceptions. The build environment blocks local browser navigation, so the real HTML/CSS and JS were loaded inline and API calls bridged to FastAPI TestClient, with temporary synthetic datasets. This is not a real network/device test. 
- Live market data: NOT verified. External Yahoo Finance DNS/network unavailable; yfinance is not installed in build environment. Setup on user's laptop will install it. No real-market backtest performed.
- Windows installation, LAN access, actual Android performance: NOT verified. No executable/APK or public hosting supplied.
- Full investment recommendation engine: blocked by missing datasets, by design.

## 0.3 cloud-ready changes
- 15/15 Python tests passed (original ten plus private cloud API, PWA asset routes, shared watchlist/export, concurrent-work gate, and startup fail-closed without token).
- JavaScript syntax checks passed for app.js and sw.js. Blueprint YAML parsed locally (not validated against the provider API).
- Docker build, hosted HTTPS, installation on actual Android, real market data, free-tier memory/cold-start, and persistence after redeployment have not been verified. The earlier browser layout verification applies to 0.2 only unless separately rerun.

- Re-ran original Chromium layout and interaction checks against 0.3: PASS at 1440x900 and 390x844 (inline UI/API bridge; not actual device or hosted browser test).
