# NSE Intraday Screener

A locally run Flask app that scans up to 500 NSE equity symbols using Yahoo Finance 5-minute and daily candles. Version 3.0 replaces the signal checklist with an auto-refreshing market watch for major Indian indices and global commodities.

## Features

- Up to 500 NSE EQ-series symbols, loaded from the official NSE equity list.
- Up to 50 pages of 10 stocks when the full 500-symbol list is available.
- Page-by-page scans, with separate five-minute result caching per page.
- BUY, SELL, NO TRADE, and data-error signals with indicator values.
- Responsive dashboard with stock signal summaries, search, filters, and accessible page navigation.
- Market watch for NIFTY 50, SENSEX, BANK NIFTY, Brent crude, Gold, and Silver, refreshed every 60 seconds with a manual refresh button.

Commodity futures quotes are shown in USD per barrel or troy ounce. Yahoo Finance prices may be delayed; each card shows the date of the latest available daily candle.

## Releases

- **v5.0.0** — Added updating line charts beneath each index and commodity card, plus chart-series data in the market API.
- **v4.0.0** — Direct Yahoo intraday chart requests for indices and commodities, 30-second market refresh, and explicit provider timestamps/delay labels.
- **v3.1.0** — Changed scans to 10 stocks per page and simplified pagination to Previous/Next buttons.
- **v3.0.0** — Replaced the signal checklist with a cached, auto-refreshing indices and commodities market watch.
- **v2.0.0** — Modern responsive dashboard, improved mobile layout, and accessible controls.
- **v1.0.0** — Initial 500-stock screener with 50-stock pagination.

If NSE blocks the official symbol-list request, the app uses a smaller built-in fallback universe.

## Run locally

Requires Python 3.9 or later.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app.py
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000) in a browser. Use **Previous** and **Next** to scan groups of 10; use **Scan this page** to refresh the current page.

## Data and risk notice

Market data comes from Yahoo Finance and may be delayed, incomplete, rate-limited, or unavailable. Signals and stop/target calculations are for research and education only, not investment advice or guaranteed trade execution. Verify prices and trading decisions with your broker.
