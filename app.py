from flask import Flask, jsonify, render_template, request
import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime
from zoneinfo import ZoneInfo
from concurrent.futures import ThreadPoolExecutor, as_completed
from threading import Lock
import time
from urllib.parse import quote as url_quote

app = Flask(__name__)

from pathlib import Path as _Path
_TEMPLATE = _Path(__file__).parent / 'templates' / 'index.html'
_TEMPLATE.parent.mkdir(parents=True, exist_ok=True)
if not _TEMPLATE.exists():
    _TEMPLATE.write_text('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">\n<title>NSE Intraday Screener</title>\n<style>\n:root{--bg:#0b1020;--panel:#121a2d;--panel2:#18233a;--text:#e8eefb;--muted:#94a3b8;--line:#26344e;--green:#25c685;--red:#ff687d;--amber:#f4bd55;--blue:#78aaff}\n*{box-sizing:border-box}body{margin:0;background:linear-gradient(140deg,#0b1020,#101a2b);color:var(--text);font:14px/1.5 Inter,ui-sans-serif,system-ui,Segoe UI,Arial}\n.wrap{max-width:1440px;margin:auto;padding:26px 22px 50px}.top{display:flex;justify-content:space-between;gap:20px;align-items:center;flex-wrap:wrap}\n.brand{display:flex;gap:12px;align-items:center}.logo{width:42px;height:42px;border-radius:13px;background:linear-gradient(135deg,#3979ed,#21c995);display:grid;place-items:center;font-weight:900;font-size:20px}\nh1{font-size:23px;margin:0;letter-spacing:-.5px}.sub{color:var(--muted);margin-top:3px}.actions{display:flex;gap:10px;align-items:center}\nbutton,select{border:1px solid var(--line);border-radius:10px;padding:10px 14px;background:var(--panel2);color:var(--text);font:inherit}\nbutton{cursor:pointer;background:#2868d9;border-color:#2868d9;font-weight:650}button:disabled{opacity:.6;cursor:wait}\n.status{color:var(--muted);font-size:12px}\n.cards{display:grid;grid-template-columns:repeat(4,1fr);gap:13px;margin:25px 0 18px}.card{background:var(--panel);border:1px solid var(--line);border-radius:15px;padding:16px}.card small{color:var(--muted)}.num{font-size:26px;font-weight:750;margin-top:5px}.green{color:var(--green)}.red{color:var(--red)}.amber{color:var(--amber)}\n.rules{background:#111b2e;border:1px solid var(--line);border-radius:14px;padding:14px 16px;margin-bottom:17px;color:#c7d3e7}.rules strong{color:#fff}.rulegrid{display:flex;gap:8px 20px;flex-wrap:wrap;margin-top:7px;font-size:12px;color:var(--muted)}\n.toolbar{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin:15px 0}.toolbar input{background:var(--panel);border:1px solid var(--line);border-radius:10px;color:var(--text);padding:10px 12px;min-width:220px}\n.tablebox{background:var(--panel);border:1px solid var(--line);border-radius:15px;overflow:hidden}table{width:100%;border-collapse:collapse;white-space:nowrap}th{text-align:right;color:var(--muted);font-size:11px;letter-spacing:.06em;text-transform:uppercase;background:#151f33;padding:13px 12px}td{text-align:right;padding:13px 12px;border-top:1px solid var(--line);font-variant-numeric:tabular-nums}th:first-child,td:first-child,th:nth-child(2),td:nth-child(2){text-align:left}\ntbody tr:hover{background:#18243a}.sym{font-weight:700}.pill{display:inline-block;padding:4px 8px;border-radius:7px;font-size:10px;font-weight:800;letter-spacing:.03em}.buy{background:#123c32;color:#5de2ae}.sell{background:#451f2b;color:#ff8797}.wait{background:#302b1d;color:#f5cd77}.err{background:#252e40;color:#9caec8}\n.reason{max-width:340px;white-space:normal;text-align:left;color:var(--muted);font-size:11px}.empty{text-align:center;padding:35px;color:var(--muted)}\n.footer{margin-top:14px;color:var(--muted);font-size:11px}.footnote{border-left:3px solid var(--amber);padding:9px 12px;background:#211f1a;color:#d8c9a5;border-radius:5px;margin-top:15px;font-size:12px}\n@media(max-width:900px){.cards{grid-template-columns:repeat(2,1fr)}.tablebox{overflow:auto}}\n@media(max-width:520px){.wrap{padding:18px 12px}.cards{gap:8px}.card{padding:12px}.num{font-size:22px}h1{font-size:19px}}\n</style></head>\n<body><div class="wrap">\n<header class="top"><div class="brand"><div class="logo">₹</div><div><h1>NSE Intraday Screener</h1><div class="sub">Yahoo Finance · 5-minute candles · Technical condition scanner</div></div></div>\n<div class="actions"><span class="status" id="updated">Not scanned yet</span><button id="scanBtn" onclick="loadData()">↻ Scan stocks</button></div></header>\n<section class="cards">\n<div class="card"><small>Stocks scanned</small><div class="num" id="total">—</div></div>\n<div class="card"><small>BUY candidates</small><div class="num green" id="buys">—</div></div>\n<div class="card"><small>SELL candidates</small><div class="num red" id="sells">—</div></div>\n<div class="card"><small>NO TRADE</small><div class="num amber" id="waits">—</div></div>\n</section>\n<section class="rules"><strong>Signal rules</strong><div class="rulegrid">\n<span>BUY: Price &gt; VWAP</span><span>EMA 9 &gt; EMA 20</span><span>RSI ≥ 55</span><span>Price &gt; Previous Day High</span><span>Volume ≥ 1.3× average</span>\n<span>SELL: reverse trend</span><span>RSI ≤ 45</span><span>Price &lt; Previous Day Low</span><span>Target = 2R</span>\n</div></section>\n<div class="toolbar"><input id="search" placeholder="Search symbol..." oninput="render()"><select id="filter" onchange="render()"><option value="ALL">All signals</option><option>BUY CANDIDATE</option><option>SELL CANDIDATE</option><option>NO TRADE</option><option>DATA ERROR</option></select><span class="status" id="duration"></span></div>\n<div class="tablebox"><table><thead><tr><th>Symbol</th><th>Signal</th><th>Price ₹</th><th>VWAP</th><th>EMA 9</th><th>EMA 20</th><th>RSI</th><th>Vol ×</th><th>Prev High</th><th>Prev Low</th><th>Entry</th><th>Stop Loss</th><th>Target (2R)</th><th>Why</th></tr></thead><tbody id="rows"><tr><td colspan="14" class="empty">Click “Scan stocks” to fetch Yahoo Finance data.</td></tr></tbody></table></div>\n<div class="footnote">Research / educational screener only — not a buy or sell recommendation. Yahoo Finance data can be delayed, incomplete or rate-limited. Confirm live prices, liquidity, order book and execution with your broker. Stop-loss and target are indicative calculations, not guaranteed fills.</div>\n        <div class="footer" id="universe">Universe: up to 50 NSE EQ-series symbols · Data interval: 5 minutes · Run locally on your computer · Not affiliated with Yahoo Finance.</div>\n</div>\n<script>\nlet allRows=[];\nconst fmt=v=>v==null?\'—\':Number(v).toLocaleString(\'en-IN\',{maximumFractionDigits:2});\nfunction badge(s){if(s===\'BUY CANDIDATE\')return \'<span class="pill buy">BUY</span>\';if(s===\'SELL CANDIDATE\')return \'<span class="pill sell">SELL</span>\';if(s===\'NO TRADE\')return \'<span class="pill wait">NO TRADE</span>\';return \'<span class="pill err">\'+s+\'</span>\'}\nfunction render(){\n const q=document.getElementById(\'search\').value.toUpperCase(), f=document.getElementById(\'filter\').value;\n const rows=allRows.filter(x=>(x.symbol||\'\').includes(q)&&(f===\'ALL\'||x.signal===f));\n document.getElementById(\'rows\').innerHTML=rows.length?rows.map(x=>`<tr>\n <td class="sym">${x.symbol}</td><td>${badge(x.signal)}</td><td>${fmt(x.price)}</td><td>${fmt(x.vwap)}</td><td>${fmt(x.ema9)}</td><td>${fmt(x.ema20)}</td><td>${fmt(x.rsi)}</td><td>${x.volume_ratio==null?\'—\':fmt(x.volume_ratio)+\'×\'}</td><td>${fmt(x.prev_high)}</td><td>${fmt(x.prev_low)}</td><td>${fmt(x.entry)}</td><td>${fmt(x.stop_loss)}</td><td>${fmt(x.target)}</td><td class="reason">${x.reason||\'\'}</td></tr>`).join(\'\'):\'<tr><td colspan="14" class="empty">No matching stocks.</td></tr>\';\n}\nasync function loadData(){\n const btn=document.getElementById(\'scanBtn\');btn.disabled=true;btn.textContent=\'Scanning…\';\n document.getElementById(\'rows\').innerHTML=\'<tr><td colspan="14" class="empty">Fetching 5-minute candles from Yahoo Finance. This can take a minute…</td></tr>\';\n try{\n  const r=await fetch(\'/api/scan\');if(!r.ok)throw new Error(\'Server returned \'+r.status);\n  const d=await r.json();allRows=d.results||[];\n  document.getElementById(\'total\').textContent=d.count;\n  document.getElementById(\'buys\').textContent=allRows.filter(x=>x.signal===\'BUY CANDIDATE\').length;\n  document.getElementById(\'sells\').textContent=allRows.filter(x=>x.signal===\'SELL CANDIDATE\').length;\n  document.getElementById(\'waits\').textContent=allRows.filter(x=>x.signal===\'NO TRADE\').length;\n  document.getElementById(\'updated\').textContent=\'Updated: \'+d.updated;\n  document.getElementById(\'duration\').textContent=\'Scan took \'+d.duration+\'s\';\n  document.getElementById(\'universe\').textContent=\'Universe: \'+(d.universe_source||\'NSE symbols\')+\' · Returned \'+d.count+\' scan results · 5-minute data · Not affiliated with Yahoo Finance.\';\n  render();\n }catch(e){document.getElementById(\'rows\').innerHTML=\'<tr><td colspan="14" class="empty">Could not load data: \'+e.message+\'. Check internet connection and restart the app.</td></tr>\'}\n finally{btn.disabled=false;btn.textContent=\'↻ Scan stocks\'}\n}\nwindow.addEventListener(\'load\',()=>loadData());\n</script></body></html>', encoding='utf-8')


# Dynamically load up to 500 NSE equity symbols from the official NSE equity list.
# The list is refreshed at app startup. Yahoo Finance symbols use the .NS suffix.
import requests

NSE_EQUITY_CSV = "https://archives.nseindia.com/content/equities/EQUITY_L.csv"
MAX_STOCKS = 500
PAGE_SIZE = 10

def load_nse_universe():
    try:
        headers = {
            "User-Agent": "Mozilla/5.0",
            "Accept": "text/csv,*/*",
            "Referer": "https://www.nseindia.com/"
        }
        response = requests.get(NSE_EQUITY_CSV, headers=headers, timeout=25)
        response.raise_for_status()
        from io import StringIO
        universe = pd.read_csv(StringIO(response.text))
        universe.columns = [str(c).strip().upper() for c in universe.columns]
        if "SYMBOL" not in universe.columns:
            raise ValueError("NSE equity CSV did not contain SYMBOL column")
        if "SERIES" in universe.columns:
            universe = universe[universe["SERIES"].astype(str).str.strip().eq("EQ")]
        symbols = (
            universe["SYMBOL"].dropna().astype(str).str.strip()
            .loc[lambda s: s.str.match(r"^[A-Z0-9&-]+$")]
            .drop_duplicates().sort_values().tolist()
        )
        if len(symbols) < MAX_STOCKS:
            raise ValueError(f"NSE returned only {len(symbols)} equity symbols")
        return [f"{s}.NS" for s in symbols[:MAX_STOCKS]], f"NSE official equity list (first {MAX_STOCKS} symbols alphabetically)"
    except Exception as exc:
        # Fallback keeps the site usable if NSE blocks a request; extend this list as needed.
        fallback = [
            "RELIANCE.NS","HDFCBANK.NS","ICICIBANK.NS","SBIN.NS","AXISBANK.NS",
            "KOTAKBANK.NS","INDUSINDBK.NS","BANKBARODA.NS","PNB.NS","FEDERALBNK.NS",
            "INFY.NS","TCS.NS","HCLTECH.NS","WIPRO.NS","TECHM.NS","LTIM.NS",
            "BHARTIARTL.NS","ITC.NS","HINDUNILVR.NS","TATAMOTORS.NS","M&M.NS",
            "MARUTI.NS","BAJAJ-AUTO.NS","EICHERMOT.NS","TATASTEEL.NS","JSWSTEEL.NS",
            "HINDALCO.NS","COALINDIA.NS","NTPC.NS","POWERGRID.NS","ONGC.NS","BPCL.NS",
            "IOC.NS","ADANIENT.NS","ADANIPORTS.NS","LT.NS","BEL.NS","TRENT.NS",
            "SUNPHARMA.NS","DRREDDY.NS","CIPLA.NS","APOLLOHOSP.NS","ASIANPAINT.NS",
            "ULTRACEMCO.NS","GRASIM.NS","TITAN.NS","NESTLEIND.NS","SBILIFE.NS","HDFCLIFE.NS"
        ]
        return fallback, f"NSE list unavailable; fallback universe only ({type(exc).__name__})"

STOCKS, UNIVERSE_SOURCE = load_nse_universe()
SCAN_CACHE = {}
MARKET_INSTRUMENTS = [
    {"id": "nifty50", "name": "NIFTY 50", "symbol": "^NSEI", "unit": "pts"},
    {"id": "sensex", "name": "SENSEX", "symbol": "^BSESN", "unit": "pts"},
    {"id": "banknifty", "name": "BANK NIFTY", "symbol": "^NSEBANK", "unit": "pts"},
    {"id": "brent", "name": "BRENT CRUDE", "symbol": "BZ=F", "unit": "USD / bbl"},
    {"id": "gold", "name": "GOLD", "symbol": "GC=F", "unit": "USD / oz"},
    {"id": "silver", "name": "SILVER", "symbol": "SI=F", "unit": "USD / oz"},
]
MARKET_CACHE = {"payload": None, "expires": 0}
MARKET_CACHE_LOCK = Lock()

def clean_num(x):
    try:
        v = float(x)
        return round(v, 2) if np.isfinite(v) else None
    except Exception:
        return None

def fetch_market_quote(instrument):
    quote = {
        "id": instrument["id"],
        "name": instrument["name"],
        "symbol": instrument["symbol"],
        "unit": instrument["unit"],
        "price": None,
        "change": None,
        "change_percent": None,
        "as_of": None,
        "error": None,
        "series": [],
    }
    try:
        chart_url = (
            "https://query1.finance.yahoo.com/v8/finance/chart/"
            f"{url_quote(instrument['symbol'], safe='')}"
            "?range=5d&interval=5m"
        )
        response = requests.get(
            chart_url,
            headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"},
            timeout=20,
        )
        response.raise_for_status()
        chart = response.json()["chart"]["result"][0]
        meta = chart.get("meta") or {}
        timestamps = chart.get("timestamp") or []
        closes = (chart.get("indicators", {}).get("quote", [{}])[0].get("close") or [])
        valid = [
            (timestamp, float(close))
            for timestamp, close in zip(timestamps, closes)
            if timestamp is not None and close is not None and np.isfinite(close)
        ]
        if not valid:
            raise ValueError("Yahoo chart returned no recent intraday candles")

        latest_timestamp, price = valid[-1]
        previous_close = next(
            (meta.get(key) for key in ("chartPreviousClose", "previousClose", "regularMarketPreviousClose")
             if meta.get(key) is not None),
            None,
        )
        previous_close = float(previous_close) if previous_close is not None else None
        change = price - previous_close if previous_close is not None else None
        change_percent = change / previous_close * 100 if previous_close else None
        timezone_name = meta.get("exchangeTimezoneName") or "Asia/Kolkata"
        try:
            timestamp_zone = ZoneInfo(timezone_name)
        except Exception:
            timestamp_zone = ZoneInfo("Asia/Kolkata")
        quote["price"] = clean_num(price)
        quote["change"] = clean_num(change)
        quote["change_percent"] = clean_num(change_percent)
        quote["as_of"] = datetime.fromtimestamp(latest_timestamp, timestamp_zone).strftime("%d %b %Y, %H:%M")
        quote["delay_note"] = "Intraday/delayed 5-minute candle"
        quote["source"] = "Yahoo chart"
        quote["series"] = [
            {"time": int(timestamp), "close": clean_num(close)}
            for timestamp, close in valid[-60:]
            if clean_num(close) is not None
        ]
        return quote
    except Exception:
        pass

    try:
        ticker = yf.Ticker(instrument["symbol"])
        intraday = ticker.history(
            period="5d", interval="5m", auto_adjust=False, prepost=False, timeout=15
        )
        daily = ticker.history(
            period="10d", interval="1d", auto_adjust=False, prepost=False, timeout=15
        )
        history = intraday
        intraday_available = (
            intraday is not None
            and not intraday.empty
            and "Close" in intraday
            and not intraday["Close"].dropna().empty
        )
        if not intraday_available:
            history = daily
        if history is None or history.empty or "Close" not in history:
            raise ValueError("Yahoo Finance returned no recent quote")

        closes = history["Close"].dropna()
        if closes.empty:
            raise ValueError("Yahoo Finance returned no recent closing price")

        price = float(closes.iloc[-1])
        if intraday_available and daily is not None and not daily.empty and "Close" in daily:
            daily_closes = daily["Close"].dropna()
            previous_close = float(daily_closes.iloc[-2]) if len(daily_closes) > 1 else (
                float(daily_closes.iloc[-1]) if not daily_closes.empty else None
            )
        else:
            previous_close = float(closes.iloc[-2]) if len(closes) > 1 else None
        change = price - previous_close if previous_close is not None else None
        change_percent = change / previous_close * 100 if previous_close else None
        quote["price"] = clean_num(price)
        quote["change"] = clean_num(change)
        quote["change_percent"] = clean_num(change_percent)
        quote["as_of"] = history.index[-1].strftime(
            "%d %b %Y, %H:%M" if intraday_available else "%d %b %Y"
        )
        quote["delay_note"] = "Delayed 5-minute quote" if intraday_available else "Latest available daily candle"
        quote["source"] = "Yahoo Finance"
        quote["series"] = [
            {"time": int(timestamp.timestamp()), "close": clean_num(float(close))}
            for timestamp, close in zip(history.index[-60:], closes.iloc[-60:])
            if np.isfinite(float(close))
        ]
    except Exception as exc:
        quote["error"] = str(exc)[:150]
    return quote

def scan_one(symbol):
    try:
        ticker = yf.Ticker(symbol)
        intraday = ticker.history(period="5d", interval="5m", auto_adjust=False, prepost=False, timeout=15)
        daily = ticker.history(period="10d", interval="1d", auto_adjust=False, prepost=False, timeout=15)
        if intraday is None or len(intraday) < 25 or daily is None or len(daily) < 2:
            return {"symbol": symbol, "signal": "INSUFFICIENT DATA", "reason": "Yahoo data not available"}

        intraday = intraday.dropna(subset=["Close", "High", "Low", "Volume"]).copy()
        # Work only with the latest NSE session for VWAP and recent price action.
        idx = intraday.index
        if getattr(idx, "tz", None) is not None:
            local_dates = idx.tz_convert("Asia/Kolkata").date
        else:
            local_dates = idx.date
        today = local_dates[-1]
        day = intraday[[d == today for d in local_dates]].copy()
        if len(day) < 5:
            day = intraday.tail(30).copy()

        close = intraday["Close"]
        ema9 = close.ewm(span=9, adjust=False).mean()
        ema20 = close.ewm(span=20, adjust=False).mean()

        delta = close.diff()
        gain = delta.clip(lower=0).ewm(alpha=1/14, adjust=False).mean()
        loss = (-delta.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
        rs = gain / loss.replace(0, np.nan)
        rsi = 100 - (100 / (1 + rs))

        typical = (day["High"] + day["Low"] + day["Close"]) / 3
        vol = day["Volume"].fillna(0)
        cumvol = vol.cumsum()
        vwap_series = (typical * vol).cumsum() / cumvol.replace(0, np.nan)
        vwap = float(vwap_series.iloc[-1]) if len(vwap_series) else np.nan

        last = intraday.iloc[-1]
        price = float(last["Close"])
        e9, e20 = float(ema9.iloc[-1]), float(ema20.iloc[-1])
        rv = float(rsi.iloc[-1]) if pd.notna(rsi.iloc[-1]) else 50.0

        # Previous completed daily candle; daily history may include today's partial candle.
        prev = daily.iloc[-2]
        prev_high, prev_low = float(prev["High"]), float(prev["Low"])

        vols = intraday["Volume"].tail(21).iloc[:-1]
        avg_vol = float(vols.mean()) if len(vols) else 0
        curr_vol = float(last["Volume"]) if pd.notna(last["Volume"]) else 0
        vol_ratio = curr_vol / avg_vol if avg_vol > 0 else 0

        recent = day.tail(6)
        swing_low = float(recent["Low"].min())
        swing_high = float(recent["High"].max())

        buy = price > vwap and e9 > e20 and rv >= 55 and price > prev_high and vol_ratio >= 1.3
        sell = price < vwap and e9 < e20 and rv <= 45 and price < prev_low and vol_ratio >= 1.3

        if buy:
            signal = "BUY CANDIDATE"
            entry = price
            sl = min(swing_low, entry * 0.995)
            risk = max(entry - sl, entry * 0.002)
            target = entry + 2 * risk
            reason = "Above VWAP • EMA9 > EMA20 • RSI ≥ 55 • Previous-day high breakout • Volume confirmation"
        elif sell:
            signal = "SELL CANDIDATE"
            entry = price
            sl = max(swing_high, entry * 1.005)
            risk = max(sl - entry, entry * 0.002)
            target = entry - 2 * risk
            reason = "Below VWAP • EMA9 < EMA20 • RSI ≤ 45 • Previous-day low breakdown • Volume confirmation"
        else:
            signal = "NO TRADE"
            entry = sl = target = None
            missing = []
            if price <= vwap: missing.append("below VWAP")
            if price >= vwap: missing.append("above VWAP")
            if not (e9 > e20): missing.append("EMA trend not bullish")
            if not (e9 < e20): missing.append("EMA trend not bearish")
            if not (price > prev_high or price < prev_low): missing.append("no PDH/PDL break")
            if vol_ratio < 1.3: missing.append("volume not confirmed")
            reason = "Conditions incomplete: " + ", ".join(missing[:3])

        return {
            "symbol": symbol.replace(".NS", ""),
            "signal": signal,
            "price": clean_num(price),
            "vwap": clean_num(vwap),
            "ema9": clean_num(e9),
            "ema20": clean_num(e20),
            "rsi": clean_num(rv),
            "volume_ratio": clean_num(vol_ratio),
            "prev_high": clean_num(prev_high),
            "prev_low": clean_num(prev_low),
            "entry": clean_num(entry),
            "stop_loss": clean_num(sl),
            "target": clean_num(target),
            "reason": reason
        }
    except Exception as e:
        return {"symbol": symbol.replace(".NS", ""), "signal": "DATA ERROR", "reason": str(e)[:150]}

@app.route("/")
def home():
    return render_template("index.html")

@app.route("/api/health")
def health():
    return jsonify({"status": "ok", "stocks_loaded": len(STOCKS), "page_size": PAGE_SIZE,
                    "page_count": (len(STOCKS) + PAGE_SIZE - 1) // PAGE_SIZE,
                    "universe_source": UNIVERSE_SOURCE})

@app.route("/api/markets")
def markets():
    force = request.args.get("refresh") == "1"
    with MARKET_CACHE_LOCK:
        now_epoch = time.time()
        if not force and MARKET_CACHE["payload"] is not None and now_epoch < MARKET_CACHE["expires"]:
            payload = dict(MARKET_CACHE["payload"])
            payload["cached"] = True
            return jsonify(payload)

        with ThreadPoolExecutor(max_workers=2) as pool:
            quotes = list(pool.map(fetch_market_quote, MARKET_INSTRUMENTS))

        updated = datetime.now(ZoneInfo("Asia/Kolkata")).strftime("%d %b %Y, %I:%M:%S %p IST")
        payload = {
            "updated": updated,
            "cached": False,
            "source": "Yahoo Finance",
            "quotes": quotes,
            "note": "Quotes may be delayed; each card shows the latest available intraday or daily timestamp.",
        }
        MARKET_CACHE["payload"] = payload
        MARKET_CACHE["expires"] = time.time() + 30
        return jsonify(payload)

@app.route("/api/scan")
def scan():
    try:
        page = int(request.args.get("page", "1"))
    except ValueError:
        return jsonify({"error": "page must be a positive integer"}), 400

    page_count = (len(STOCKS) + PAGE_SIZE - 1) // PAGE_SIZE
    if page < 1 or page > page_count:
        return jsonify({"error": f"page must be between 1 and {page_count}"}), 400

    force = request.args.get("force") == "1"
    page_stocks = STOCKS[(page - 1) * PAGE_SIZE:page * PAGE_SIZE]
    started = time.time()
    now_epoch = time.time()
    cached = SCAN_CACHE.get(page)
    if not force and cached is not None and now_epoch < cached["expires"]:
        payload = cached["payload"].copy()
        payload["duration"] = 0.0
        payload["cached"] = True
        return jsonify(payload)

    results = []
    # Moderate concurrency to reduce Yahoo rate-limit risk.
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = [pool.submit(scan_one, s) for s in page_stocks]
        for future in as_completed(futures):
            results.append(future.result())
    order = {"BUY CANDIDATE": 0, "SELL CANDIDATE": 1, "NO TRADE": 2, "INSUFFICIENT DATA": 3, "DATA ERROR": 4}
    results.sort(key=lambda x: (order.get(x["signal"], 9), x["symbol"]))
    now = datetime.now(ZoneInfo("Asia/Kolkata")).strftime("%d %b %Y, %I:%M:%S %p IST")
    payload = {"updated": now, "duration": round(time.time()-started, 1), "count": len(results), "results": results,
               "page": page, "page_size": PAGE_SIZE, "page_count": page_count, "total_stocks": len(STOCKS),
               "universe_source": UNIVERSE_SOURCE, "cached": False,
               "note": "Yahoo Finance data may be delayed, rate-limited or unavailable. Verify quotes with your broker before trading."}
    SCAN_CACHE[page] = {"payload": payload, "expires": time.time() + 300}
    return jsonify(payload)

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False, threaded=True, use_reloader=False)
