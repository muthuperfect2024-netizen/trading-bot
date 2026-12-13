import pro_filter
import subprocess, sys, os, csv, json, time, urllib.request, urllib.parse
from datetime import datetime, timedelta
import yfinance as yf
import pandas as pd
import pattern_liquidity_engine as ple

WATCHLIST_FILE = "watchlist.txt"
LOG_FILE = "paper_trades_log.csv"
CONFIG_FILE = "config.json"
REFRESH_SECONDS = 5

MTF_CACHE = {}
MTF_LAST_FETCH = 0
INDEX_TREND_CACHE = {"IN": True, "US": True, "last": 0}

def load_config():
    cfg = {
        "india_capital_inr": 100000,
        "us_capital_usd": 10000,
        "risk_per_trade_pct": 1.0,
        "stop_loss_pct": 2.0,
        "target_pct": 4.0,
        "sec_user_agent": "TraderUser trader@example.com",
        "telegram_bot_token": "",
        "telegram_chat_id": "",
        "ntfy_topic": "Start_Trading_Bot0526"
    }
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                cfg.update(json.load(f))
        except Exception:
            pass
    return cfg

def send_mobile_ntfy(cfg, msg):
    topic = cfg.get("ntfy_topic", "").strip()
    if topic:
        try:
            req = urllib.request.Request(
                f"https://ntfy.sh/{topic}",
                data=msg.encode("utf-8"),
                headers={"Title": "Pro Trading Alert", "Priority": "high"}
            )
            urllib.request.urlopen(req, timeout=5)
        except Exception:
            pass

def send_telegram_alert(cfg, msg):
    send_mobile_ntfy(cfg, msg)
    t, c = cfg.get("telegram_bot_token", "").strip(), cfg.get("telegram_chat_id", "").strip()
    if t and c:
        try:
            urllib.request.urlopen(
                f"https://api.telegram.org/bot{t}/sendMessage",
                data=urllib.parse.urlencode({"chat_id": c, "text": msg}).encode("utf-8"),
                timeout=5
            )
        except Exception:
            pass

def run_skill(args):
    try:
        res = subprocess.run([sys.executable] + args, capture_output=True, text=True, timeout=30)
        return (res.stdout.strip() or res.stderr.strip() or "Completed")[:500]
    except Exception as e:
        return f"Info: {e}"

def fetch_11_skills(us_ticker, ua):
    return {
        "1. Scanner (US Setup)": run_skill(["trader-scanner/scan.py", "--help"]),
        "2. News (US)": run_skill(["trader-news/news.py", "--tickers", us_ticker, "--no-sec"]),
        "3. Entry Signal": run_skill(["trader-entry/entry.py", "check", us_ticker]),
        "4. Exit Levels": run_skill(["trader-exit/exit.py", "show", "--help"]),
        "5. Time Machine": run_skill(["trader-timemachine/timemachine.py", "--help"]),
        "6. Risk Check": run_skill(["trader-risk/check.py", "--help"]),
        "7. Budget / Sizing": run_skill(["trader-budget/size.py", "--help"]),
        "8. Broker Ticket": run_skill(["trader-broker/ticket.py", "--help"]),
        "9. Price Alerts": run_skill(["trader-alerts/alerts.py", "quote", us_ticker]),
        "10. SEC Analyst": run_skill(["trader-analyst/facts.py", "--user-agent", ua, "--no-filings", us_ticker]),
        "11. Pelosi Tracker": run_skill(["trader-pelosi/ptr.py", "index"]),
    }

def load_categorized_watchlist():
    cats, cur = {}, "GENERAL"
    if not os.path.exists(WATCHLIST_FILE):
        return {"NSE": ["RELIANCE.NS", "TCS.NS"]}
    with open(WATCHLIST_FILE, "r", encoding="utf-8") as f:
        for line in f:
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            if s.startswith("[") and s.endswith("]"):
                cur = s[1:-1].strip()
                cats.setdefault(cur, [])
            else:
                cats.setdefault(cur, []).append(s.upper())
    return cats

def get_currency(sym):
    return "₹" if (sym.endswith(".NS") or sym.endswith(".BO")) else "$"

def compute_rsi(series, period=14):
    d = series.diff()
    g = d.clip(lower=0).rolling(period).mean()
    l = (-d.clip(upper=0)).rolling(period).mean()
    return 100 - (100 / (1 + (g / l.replace(0, 1e-9))))

def compute_atr(df, period=14):
    high_low = df['High'] - df['Low']
    high_close = (df['High'] - df['Close'].shift()).abs()
    low_close = (df['Low'] - df['Close'].shift()).abs()
    tr = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
    return float(tr.rolling(period).mean().iloc[-1])

def check_market_index_health():
    global INDEX_TREND_CACHE
    if time.time() - INDEX_TREND_CACHE["last"] < 300:
        return INDEX_TREND_CACHE["IN"], INDEX_TREND_CACHE["US"]
    for key, idx_sym in [("IN", "^NSEI"), ("US", "^GSPC")]:
        try:
            idf = yf.download(idx_sym, period="1mo", interval="1d", progress=False, auto_adjust=True)
            if isinstance(idf.columns, pd.MultiIndex):
                idf.columns = idf.columns.get_level_values(0)
            if len(idf) >= 10:
                ema10 = float(idf['Close'].ewm(span=10).mean().iloc[-1])
                INDEX_TREND_CACHE[key] = float(idf['Close'].iloc[-1]) >= (ema10 * 0.995)
        except Exception:
            pass
    INDEX_TREND_CACHE["last"] = time.time()
    return INDEX_TREND_CACHE["IN"], INDEX_TREND_CACHE["US"]

def is_indian_opening_trap():
    now = datetime.now()
    if now.weekday() < 5 and now.hour == 9 and 15 <= now.minute < 30:
        return True
    return False

def get_background_mtf_and_liquidity(sym, df_daily, refresh_mtf=False):
    global MTF_CACHE
    liq_status = "Normal Liq"
    if len(df_daily) >= 15:
        rec_h = float(df_daily['High'].iloc[-15:-1].max())
        rec_l = float(df_daily['Low'].iloc[-15:-1].min())
        lh = float(df_daily['High'].iloc[-1])
        ll = float(df_daily['Low'].iloc[-1])
        lc = float(df_daily['Close'].iloc[-1])
        v_avg = float(df_daily['Volume'].iloc[-15:-1].mean())
        lv = float(df_daily['Volume'].iloc[-1])
        if ll < rec_l and lc > rec_l:
            liq_status = "SSL Sweep (Bull Liq)"
        elif lh > rec_h and lc < rec_h:
            liq_status = "BSL Sweep (Bear Liq)"
        elif lv > 1.5 * v_avg > 0:
            liq_status = "High Liq Pool"

    if refresh_mtf or sym not in MTF_CACHE:
        try:
            tf_str, _ = ple.analyze_mtf_and_liquidity(sym, df_daily)
            MTF_CACHE[sym] = tf_str
        except Exception:
            ema20_d = float(df_daily['Close'].ewm(span=20).mean().iloc[-1])
            MTF_CACHE[sym] = "1D:UP (Bull MTF)" if float(df_daily['Close'].iloc[-1]) > ema20_d else "1D:DN (Bear MTF)"

    return MTF_CACHE[sym], liq_status

def fetch_batch_data(all_symbols, cfg):
    global MTF_LAST_FETCH
    refresh_mtf = (time.time() - MTF_LAST_FETCH) > 300 or not MTF_CACHE
    in_bull, us_bull = check_market_index_health()
    in_trap = is_indian_opening_trap()
    uniq = list(set(all_symbols))
    res, charts = {}, {}
    try:
        data = yf.download(uniq, period="3mo", interval="1d", group_by="ticker", progress=False, threads=True)
        for sym in uniq:
            try:
                df = (data[sym] if len(uniq) > 1 else data).dropna(subset=['Open', 'High', 'Low', 'Close'])
                if len(df) < 20:
                    continue
                c = df['Close']
                v = df['Volume'] if 'Volume' in df else pd.Series([0]*len(df), index=df.index)
                curr, prev = float(c.iloc[-1]), float(c.iloc[-2])
                sma_s = c.rolling(20).mean()
                sma20 = float(sma_s.iloc[-1])
                rsi_v = float(compute_rsi(c, 14).iloc[-1])
                atr_v = compute_atr(df, 14)
                chg = ((curr - prev) / prev) * 100
                v_tag = "HIGH VOL" if (len(v) >= 10 and float(v.iloc[-1]) > float(v.iloc[-10:-1].mean()) * 1.5 > 0) else "Normal"

                # Silent background: 72 Candlestick Patterns + Multi-Timeframe + Liquidity
                pat_name, pat_bias = ple.detect_all_72_patterns(df)
                tf_info, liq_info = get_background_mtf_and_liquidity(sym, df, refresh_mtf=refresh_mtf)

                cs = get_currency(sym)
                mkt_ok = (in_bull and not in_trap) if cs == "₹" else us_bull

                # 5-Point Strict Confluence Score
                points = 0
                if curr > sma20: points += 1
                if 45 <= rsi_v <= 68: points += 1
                if pat_bias == "BULLISH": points += 1
                if "Bull MTF" in tf_info: points += 1
                if "Bull Liq" in liq_info or v_tag == "HIGH VOL": points += 1

                bear_block = (pat_bias == "BEARISH") or ("Bear Liq" in liq_info)

                if mkt_ok and points >= 4 and not bear_block:
                    sig, sc = "STRONG BUY", 3
                elif curr > sma20 and rsi_v >= 70:
                    sig, sc = "BUY (Overbought)", 2
                elif rsi_v < 30:
                    sig, sc = "OVERSOLD WATCH", 1
                else:
                    sig, sc = "WAIT (Bearish)", 0

                sl_dist = max(atr_v * 1.5, curr * (cfg["stop_loss_pct"] / 100.0) * 0.75)
                sl = round(curr - sl_dist, 2)
                tgt = round(curr + (sl_dist * 2.5), 2)

                sub, sub_s = df.tail(45), sma_s.tail(45)
                candles, vols, sline = [], [], []
                for dt, rd in sub.iterrows():
                    ts = dt.strftime("%Y-%m-%d")
                    ov, hv, lv, cv = round(float(rd['Open']), 2), round(float(rd['High']), 2), round(float(rd['Low']), 2), round(float(rd['Close']), 2)
                    vv = float(rd['Volume']) if 'Volume' in rd and pd.notna(rd['Volume']) else 0
                    candles.append({"time": ts, "open": ov, "high": hv, "low": lv, "close": cv})
                    vols.append({"time": ts, "value": vv, "color": "rgba(34,197,94,0.45)" if cv >= ov else "rgba(239,68,68,0.45)"})
                    if pd.notna(sub_s.loc[dt]):
                        sline.append({"time": ts, "value": round(float(sub_s.loc[dt]), 2)})

                charts[sym] = {
                    "dates": [d.strftime("%m-%d") for d in sub.tail(25).index],
                    "close": [round(float(x), 2) for x in sub['Close'].tail(25)],
                    "sma20": [round(float(x), 2) if pd.notna(x) else None for x in sub_s.tail(25)],
                    "candles": candles, "volumes": vols, "sma_line": sline,
                    "sl": sl, "target": tgt, "curr": round(curr, 2), "currency": cs,
                    "signal": sig, "rsi": f"{rsi_v:.1f}"
                }
                res[sym] = {
                    "symbol": sym, "currency": cs, "price": f"{cs}{curr:,.2f}",
                    "change": f"{chg:+.2f}%", "chg_num": chg, "sma20": f"{cs}{sma20:,.2f}",
                    "rsi": f"{rsi_v:.1f}", "vol": v_tag, "signal": sig, "score": sc,
                    "sl": f"{cs}{sl:,.2f}", "target": f"{cs}{tgt:,.2f}",
                    "raw_price": round(curr, 2), "raw_sl": sl, "raw_target": tgt
                }
            except Exception:
                continue
        if refresh_mtf:
            MTF_LAST_FETCH = time.time()
    except Exception as e:
        print(f"Fetch warning: {e}")
    return res, charts

def update_paper_log(all_res, cfg):
    today = datetime.now().strftime("%Y-%m-%d")
    cutoff = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")
    fn = ["Date", "Symbol", "Currency", "Entry_Price", "Qty", "Stop_Loss", "Target", "Current_Price", "Status", "PnL"]
    rows, alert, msgs = [], False, []
    if os.path.exists(LOG_FILE):
        with open(LOG_FILE, "r", encoding="utf-8") as f:
            rows = [r for r in csv.DictReader(f) if r.get("Date", "") >= cutoff]
    pmap = {r["symbol"]: r["raw_price"] for r in all_res if r}
    opens = set()
    for row in rows:
        sym = row["Symbol"]
        if row["Status"] == "OPEN":
            opens.add(sym)
            if sym in pmap:
                curr, entry, qty, sl, tgt = pmap[sym], float(row["Entry_Price"]), int(row["Qty"]), float(row["Stop_Loss"]), float(row["Target"])
                row["Current_Price"] = f"{curr:.2f}"
                pnl = (curr - entry) * qty
                row["PnL"] = f"{pnl:+.2f}"
                if curr >= tgt:
                    row["Status"] = "TARGET HIT (WIN)"
                    alert = True
                    msgs.append(f"TARGET HIT: {sym}")
                elif curr <= sl:
                    row["Status"] = "TRAIL WIN (LOCKED)" if sl >= entry else "SL HIT (LOSS)"
                    alert = True
                    msgs.append(f"{row['Status']}: {sym}")
    for r in all_res:
        if r and r["signal"] == "STRONG BUY" and r["symbol"] not in opens:
            cap = cfg["india_capital_inr"] if r["currency"] == "₹" else cfg["us_capital_usd"]
            risk_amt = cap * (cfg["risk_per_trade_pct"] / 100.0)
            sl_diff = max(0.01, r["raw_price"] - r["raw_sl"])
            qty = max(1, int(risk_amt / sl_diff))
            rows.append({
                "Date": today, "Symbol": r["symbol"], "Currency": r["currency"],
                "Entry_Price": f"{r['raw_price']:.2f}", "Qty": str(qty),
                "Stop_Loss": f"{r['raw_sl']:.2f}", "Target": f"{r['raw_target']:.2f}",
                "Current_Price": f"{r['raw_price']:.2f}", "Status": "OPEN", "PnL": "0.00"
            })
            alert = True
            msgs.append(f"PRO STRONG BUY (4/5+): {r['symbol']} @ {r['price']}")
    with open(LOG_FILE, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fn)
        w.writeheader()
        w.writerows(rows)
    if msgs:
        send_telegram_alert(cfg, "\n".join(msgs[:10]))
    return rows, alert

def build_static_shell():
    html = """<!DOCTYPE html><html><head><meta charset="UTF-8">
<title>Ultimate 11-in-1 Pro Trading Terminal (Zero-Blink Live)</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
<script src="https://unpkg.com/lightweight-charts@4.1.3/dist/lightweight-charts.standalone.production.js"></script>
<style>
  body { font-family: 'Segoe UI', sans-serif; background: #0b1120; color: #e2e8f0; margin: 20px; }
  h1, h2 { color: #38bdf8; margin-bottom: 8px; }
  .topbar { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 10px; margin-bottom: 14px; }
  .badge { background: #16a34a; padding: 4px 10px; border-radius: 6px; font-size: 13px; color: white; }
  .cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 14px; margin-bottom: 20px; }
  .card { background: #1e293b; padding: 14px 18px; border-radius: 10px; border-left: 4px solid #38bdf8; }
  .card h4 { margin: 0 0 6px 0; color: #94a3b8; font-size: 13px; }
  .card .val { font-size: 21px; font-weight: bold; }
  .chart-box { background: #1e293b; padding: 16px; border-radius: 10px; margin-bottom: 24px; border: 1px solid #334155; }
  .search-box, select { padding: 9px 14px; border-radius: 8px; border: 1px solid #334155; background: #0f172a; color: white; font-size: 14px; }
  table { width: 100%; border-collapse: collapse; margin-bottom: 24px; background: #1e293b; }
  th, td { padding: 9px 12px; border: 1px solid #334155; text-align: left; font-size: 14px; }
  th { background: #1d4ed8; color: white; }
  tr:hover { background: #26354d; cursor: pointer; }
  .buy, .win { color: #4ade80; font-weight: bold; }
  .wait { color: #facc15; font-weight: bold; }
  .loss { color: #f87171; font-weight: bold; }
  .vol-hot { color: #fb923c; font-weight: bold; }
  .skills-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(340px, 1fr)); gap: 14px; }
  .skill-card { background: #1e293b; padding: 12px; border-radius: 8px; border-left: 3px solid #38bdf8; }
  pre { white-space: pre-wrap; font-size: 11.5px; color: #cbd5e1; margin: 6px 0 0 0; }
  .ohlc-bar { font-size: 13px; color: #cbd5e1; background: #0f172a; padding: 8px 12px; border-radius: 6px; margin-bottom: 10px; }
  .pdf-bar { position: relative; background: #1e293b; border: 1px solid #334155; padding: 12px 16px; border-radius: 8px; margin-bottom: 14px; display: flex; flex-wrap: wrap; align-items: center; gap: 12px; }
  .cal-btn { background: #0f172a; color: #38bdf8; border: 1px solid #38bdf8; padding: 8px 16px; border-radius: 6px; font-weight: bold; cursor: pointer; font-size: 14px; display: flex; align-items: center; gap: 8px; }
  .cal-popup { display: none; position: absolute; top: 54px; left: 16px; width: 310px; background: #111827; border: 1px solid #38bdf8; border-radius: 10px; padding: 14px; box-shadow: 0 12px 30px rgba(0,0,0,0.75); z-index: 9999; }
  .cal-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; font-weight: bold; color: #f8fafc; font-size: 15px; }
  .cal-nav { background: #1e293b; color: #e2e8f0; border: 1px solid #334155; border-radius: 5px; padding: 3px 10px; cursor: pointer; font-weight: bold; }
  .cal-nav:hover { background: #2563eb; }
  .cal-grid { display: grid; grid-template-columns: repeat(7, 1fr); gap: 4px; text-align: center; }
  .cal-dow { font-size: 12px; color: #94a3b8; font-weight: bold; padding-bottom: 6px; }
  .cal-day { padding: 7px 0; border-radius: 6px; font-size: 13px; cursor: pointer; color: #cbd5e1; border: 1px solid transparent; }
  .cal-day:hover { background: #1e293b; border-color: #38bdf8; }
  .cal-has-data { background: rgba(56, 189, 248, 0.16); color: #38bdf8; font-weight: bold; }
  .cal-selected { background: #0284c7 !important; color: #ffffff !important; border: 1px solid #7dd3fc !important; font-weight: bold; }
  .cal-empty { padding: 7px 0; }
  @media print {
    body { background: white !important; color: black !important; margin: 10px; }
    .no-print { display: none !important; }
    table { background: white !important; color: black !important; border: 1px solid #000; }
    th { background: #1d4ed8 !important; color: white !important; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
    td { border: 1px solid #ccc !important; color: black !important; }
    h2 { color: #000 !important; }
  }
</style></head><body>
<div class="topbar no-print">
  <div><h1>Ultimate 11-in-1 Pro Trading Terminal <span class="badge">LIVE 5s (NO-BLINK)</span></h1>
  <small id="metaInfo">Loading live market feed...</small></div>
  <input type="text" id="searchInput" class="search-box" onkeyup="filterRows()" placeholder="Search Stock / Crypto / Metal...">
</div>
<div id="alertBanner" class="no-print" style="background:#1e293b; border:1px solid #38bdf8; border-left:5px solid #22c55e; padding:12px 16px; border-radius:8px; margin-bottom:16px; display:flex; justify-content:space-between; align-items:center;">
  <div><b style="color:#4ade80;">🔔 Live Alert Center:</b> <span id="alertText" style="color:#e2e8f0; margin-left:8px;">Initializing...</span></div>
  <button onclick="testAlert()" style="background:#2563eb; color:white; border:none; padding:7px 14px; border-radius:6px; cursor:pointer; font-weight:bold;">🔊 Test Alert Sound</button>
</div>
<div class="cards no-print" id="summaryCards"></div>
<div class="chart-box no-print">
  <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
    <h3 style="margin:0; color:#38bdf8;">Live Price & SMA20 Line Overview (Click any row below to lock stock)</h3>
    <select id="chartSelect" onchange="selectChart(this.value)"></select>
  </div>
  <canvas id="priceChart" height="60"></canvas>
</div>
<div id="tablesArea" class="no-print"></div>

<h2 id="ledgerHeading">Live Paper Trading Ledger & P&L (Last 30 Days)</h2>
<div class="pdf-bar no-print" id="calWrapper">
  <b style="color:#38bdf8;">Select Date for PDF Report:</b>
  <button type="button" class="cal-btn" onclick="toggleCalendar(event)">
    <span>📅</span> <span id="selectedDateLabel">All 1-Month (Last 30 Days)</span> <span>▼</span>
  </button>
  <button type="button" onclick="selectCalendarDate('ALL')" style="background:#1e293b; color:#e2e8f0; border:1px solid #475569; padding:8px 12px; border-radius:6px; cursor:pointer; font-weight:bold;">All 30 Days</button>
  <button type="button" onclick="downloadSelectedPDF()" style="background:#ef4444; color:white; border:none; padding:8px 16px; border-radius:6px; cursor:pointer; font-weight:bold;">⬇ Download Selected Date PDF (.pdf)</button>

  <div id="calendarPopup" class="cal-popup" onclick="event.stopPropagation()">
    <div class="cal-header">
      <button type="button" class="cal-nav" onclick="changeCalMonth(-1)">▲</button>
      <span id="calMonthYear">December, 2026</span>
      <button type="button" class="cal-nav" onclick="changeCalMonth(1)">▼</button>
    </div>
    <div class="cal-grid" id="calGrid"></div>
    <div style="margin-top:10px; font-size:11.5px; color:#94a3b8; display:flex; justify-content:space-between;">
      <span>🔵 Blue = Trades Available</span>
      <a href="javascript:void(0)" onclick="selectCalendarDate('ALL')" style="color:#38bdf8; text-decoration:none; font-weight:bold;">Show All</a>
    </div>
  </div>
</div>
<table id="ledgerTable"><thead><tr><th>Invest Date</th><th>Stock</th><th>Entry Price</th><th>Qty</th><th>Stop Loss</th><th>Target</th><th>Current Price</th><th>Status</th><th>Profit / Loss</th></tr></thead><tbody id="ledgerBody"></tbody></table>

<div class="chart-box no-print" id="candleSection">
  <div style="display:flex; flex-wrap:wrap; justify-content:space-between; align-items:center; gap:10px; margin-bottom:10px;">
    <div><h2 style="margin:0; color:#38bdf8;">Pro Interactive Candlestick Chart (OHLC + Volume + SMA20 + Target/SL)</h2>
    <small style="color:#94a3b8;">Zoom: Mouse Wheel | Pan: Click & Drag | Auto-Synced & Zero-Blink</small></div>
    <select id="candleSelect" onchange="selectChart(this.value)"></select>
  </div>
  <div id="ohlcInfo" class="ohlc-bar">Loading Candlestick Data...</div>
  <div id="candleContainer" style="width:100%; height:420px;"></div>
</div>
<h2 class="no-print">All 11 GitHub Trading Skills Live Feed</h2><div class="skills-grid no-print" id="skillsArea"></div>

<script>
let chartData = {}, myLine = null, lwChart = null, candleSeries = null, smaSeries = null, volSeries = null, slLine = null, tgtLine = null, currentCandleSym = "";
let selectedFilterDate = "ALL";
let calViewDate = new Date();
let availableTradeDates = new Set();

function renderLine(sym) {
  if (!chartData[sym]) return;
  const ctx = document.getElementById('priceChart').getContext('2d');
  if (myLine) {
    myLine.data.labels = chartData[sym].dates;
    myLine.data.datasets[0].label = sym + ' Close';
    myLine.data.datasets[0].data = chartData[sym].close;
    myLine.data.datasets[1].data = chartData[sym].sma20;
    myLine.update('none');
    return;
  }
  myLine = new Chart(ctx, {
    type: 'line',
    data: { labels: chartData[sym].dates, datasets: [
      { label: sym + ' Close', data: chartData[sym].close, borderColor: '#38bdf8', backgroundColor: 'rgba(56,189,248,0.12)', fill: true, tension: 0.25 },
      { label: 'SMA 20', data: chartData[sym].sma20, borderColor: '#facc15', borderDash: [5,5], fill: false, tension: 0.25 }
    ]},
    options: { animation: false, responsive: true, plugins: { legend: { labels: { color: '#e2e8f0' } } }, scales: { x: { ticks: { color: '#94a3b8' } }, y: { ticks: { color: '#94a3b8' } } } }
  });
}

function renderCandle(sym) {
  const d = chartData[sym]; if (!d) return;
  const box = document.getElementById('candleContainer');
  const bar = document.getElementById('ohlcInfo');
  const lc = d.candles[d.candles.length - 1];
  bar.innerHTML = `<b>${sym}</b> | Price: <b>${d.currency}${d.curr}</b> | O: ${lc.open} | H: <span style="color:#4ade80">${lc.high}</span> | L: <span style="color:#f87171">${lc.low}</span> | C: <b>${lc.close}</b> | RSI: <b>${d.rsi}</b> | Signal: <b>${d.signal}</b> | <span style="color:#4ade80">Target: ${d.currency}${d.target}</span> | <span style="color:#f87171">SL: ${d.currency}${d.sl}</span>`;
  if (typeof LightweightCharts === 'undefined') return;
  if (!lwChart) {
    lwChart = LightweightCharts.createChart(box, {
      width: box.clientWidth, height: 420,
      layout: { background: { color: '#0f172a' }, textColor: '#cbd5e1' },
      grid: { vertLines: { color: '#1e293b' }, horzLines: { color: '#1e293b' } },
      crosshair: { mode: LightweightCharts.CrosshairMode.Normal },
      rightPriceScale: { borderColor: '#334155' }, timeScale: { borderColor: '#334155', timeVisible: true }
    });
    candleSeries = lwChart.addCandlestickSeries({ upColor: '#22c55e', downColor: '#ef4444', borderDownColor: '#ef4444', borderUpColor: '#22c55e', wickDownColor: '#ef4444', wickUpColor: '#22c55e' });
    smaSeries = lwChart.addLineSeries({ color: '#facc15', lineWidth: 2, title: 'SMA 20' });
    volSeries = lwChart.addHistogramSeries({ priceFormat: { type: 'volume' }, priceScaleId: '', scaleMargins: { top: 0.8, bottom: 0 } });
  }
  candleSeries.setData(d.candles);
  smaSeries.setData(d.sma_line);
  volSeries.setData(d.volumes);
  if (tgtLine) candleSeries.removePriceLine(tgtLine);
  if (slLine) candleSeries.removePriceLine(slLine);
  tgtLine = candleSeries.createPriceLine({ price: d.target, color: '#22c55e', lineWidth: 2, lineStyle: LightweightCharts.LineStyle.Dashed, axisLabelVisible: true, title: 'TARGET' });
  slLine = candleSeries.createPriceLine({ price: d.sl, color: '#ef4444', lineWidth: 2, lineStyle: LightweightCharts.LineStyle.Dashed, axisLabelVisible: true, title: 'STOP LOSS' });
  if (currentCandleSym !== sym) { lwChart.timeScale().fitContent(); currentCandleSym = sym; }
}

function selectChart(sym) {
  if (!chartData[sym]) return;
  localStorage.setItem('my_locked_chart', sym);
  document.getElementById('chartSelect').value = sym;
  document.getElementById('candleSelect').value = sym;
  renderLine(sym); renderCandle(sym);
}

function toggleCalendar(e) {
  e.stopPropagation();
  const pop = document.getElementById('calendarPopup');
  const isOpen = pop.style.display === 'block';
  pop.style.display = isOpen ? 'none' : 'block';
  if (!isOpen) renderCalendarGrid();
}

function changeCalMonth(delta) {
  calViewDate = new Date(calViewDate.getFullYear(), calViewDate.getMonth() + delta, 1);
  renderCalendarGrid();
}

function renderCalendarGrid() {
  const months = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
  const dows = ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"];
  const year = calViewDate.getFullYear();
  const month = calViewDate.getMonth();
  document.getElementById('calMonthYear').innerText = `${months[month]}, ${year}`;

  const firstDay = new Date(year, month, 1).getDay();
  const startOffset = (firstDay === 0) ? 6 : (firstDay - 1); // Monday start like Windows Calendar
  const daysInMonth = new Date(year, month + 1, 0).getDate();

  let html = dows.map(d => `<div class="cal-dow">${d}</div>`).join('');
  for (let i = 0; i < startOffset; i++) {
    html += `<div class="cal-empty"></div>`;
  }
  for (let day = 1; day <= daysInMonth; day++) {
    const mm = String(month + 1).padStart(2, '0');
    const dd = String(day).padStart(2, '0');
    const iso = `${year}-${mm}-${dd}`;
    const hasData = availableTradeDates.has(iso);
    const isSel = (selectedFilterDate === iso);
    const cls = `cal-day ${hasData ? 'cal-has-data' : ''} ${isSel ? 'cal-selected' : ''}`;
    html += `<div class="${cls}" onclick="selectCalendarDate('${iso}')">${day}</div>`;
  }
  document.getElementById('calGrid').innerHTML = html;
}

function selectCalendarDate(dateStr) {
  selectedFilterDate = dateStr;
  const lbl = document.getElementById('selectedDateLabel');
  const hdr = document.getElementById('ledgerHeading');
  if (dateStr === 'ALL') {
    lbl.innerText = 'All 1-Month (Last 30 Days)';
    hdr.innerText = 'Live Paper Trading Ledger & P&L (Last 30 Days)';
  } else {
    lbl.innerText = `Date: ${dateStr}`;
    hdr.innerText = `Paper Trading Report — Date: ${dateStr}`;
  }
  document.getElementById('calendarPopup').style.display = 'none';
  applyLedgerDateFilter();
}

function applyLedgerDateFilter() {
  document.querySelectorAll('#ledgerBody tr').forEach(tr => {
    const rowDate = tr.children[0] ? tr.children[0].innerText.trim() : '';
    tr.style.display = (selectedFilterDate === 'ALL' || rowDate === selectedFilterDate) ? '' : 'none';
  });
}

function downloadSelectedPDF() {
  applyLedgerDateFilter();
  window.print();
}

document.addEventListener('click', function() {
  const pop = document.getElementById('calendarPopup');
  if (pop) pop.style.display = 'none';
});

function filterRows() {
  const q = document.getElementById('searchInput').value.toUpperCase();
  document.querySelectorAll('#tablesArea table tbody tr').forEach(tr => {
    tr.style.display = tr.innerText.toUpperCase().includes(q) ? '' : 'none';
  });
}

function testAlert() {
  try {
    const ctx = new (window.AudioContext || window.webkitAudioContext)();
    const osc = ctx.createOscillator(); osc.type = 'triangle'; osc.frequency.setValueAtTime(880, ctx.currentTime);
    osc.connect(ctx.destination); osc.start(); osc.stop(ctx.currentTime + 0.3);
    document.getElementById('alertText').innerHTML = "<b style='color:#facc15;'>✅ Test Alert Working! Zero-Blink Mode Active.</b>";
  } catch(e) {}
}

window.applyLiveUpdate = function(payload) {
  document.getElementById('metaInfo').innerHTML = payload.meta;
  document.getElementById('alertText').innerHTML = payload.alert_msg;
  document.getElementById('summaryCards').innerHTML = payload.cards_html;
  document.getElementById('tablesArea').innerHTML = payload.tables_html;
  document.getElementById('ledgerBody').innerHTML = payload.ledger_html;
  document.getElementById('skillsArea').innerHTML = payload.skills_html;

  availableTradeDates = new Set(
    Array.from(document.querySelectorAll('#ledgerBody tr')).map(tr => tr.children[0].innerText.trim())
  );
  applyLedgerDateFilter();
  if (document.getElementById('calendarPopup').style.display === 'block') {
    renderCalendarGrid();
  }

  chartData = payload.charts;
  const s1 = document.getElementById('chartSelect'), s2 = document.getElementById('candleSelect');
  if (s1.options.length !== payload.symbols.length) {
    const opts = payload.symbols.map(s => `<option value="${s}">${s}</option>`).join('');
    s1.innerHTML = opts; s2.innerHTML = opts;
  }
  const saved = localStorage.getItem('my_locked_chart');
  const active = (saved && chartData[saved]) ? saved : payload.def_sym;
  s1.value = active; s2.value = active;
  renderLine(active); renderCandle(active);
  filterRows();
  if (payload.beep) testAlert();
};

function fetchScriptData() {
  const old = document.getElementById('liveDataScript');
  if (old) old.remove();
  const sc = document.createElement('script');
  sc.id = 'liveDataScript';
  sc.src = 'live_data.js?t=' + Date.now();
  document.body.appendChild(sc);
}
window.onload = function() { fetchScriptData(); setInterval(fetchScriptData, 5000); };
</script></body></html>"""
    with open("dashboard.html", "w", encoding="utf-8") as f:
        f.write(html)

if __name__ == "__main__":
    print("=== Zero-Blink Ultimate Pro Terminal Started (Windows Calendar Grid + PDF Active) ===")
    build_static_shell()
    last_sk, sk_cache = 0, {}
    titles = {
        "NSE": "NSE Top 10 Stocks",
        "BSE": "BSE Top 10 Stocks",
        "PENNY_STOCKS": "Penny Stocks Top 10",
        "CRYPTO": "Crypto Top 10",
        "METALS_GOLD_SILVER_COPPER": "Gold, Silver & Copper Top 10",
        "US_TOP": "US Market Top 10 Stocks"
    }
    while True:
        t0, cfg, now = time.time(), load_config(), datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cats = load_categorized_watchlist()
        syms = [s for v in cats.values() for s in v]
        if time.time() - last_sk > 900 or not sk_cache:
            sk_cache = fetch_11_skills(cats.get("US_TOP", ["NVDA"])[0], cfg["sec_user_agent"])
            last_sk = time.time()
        dmap, cpay = fetch_batch_data(syms, cfg)
        ctop, avalid = {}, []
        for c, slist in cats.items():
            v = sorted([dmap[s] for s in slist if s in dmap], key=lambda x: (x["score"], x["chg_num"]), reverse=True)[:10]
            ctop[c] = v
            avalid.extend(v)
        logs, alrt = update_paper_log(avalid, cfg)
        pro_filter.apply_discipline_to_ledger()

        if os.path.exists(LOG_FILE):
            with open(LOG_FILE, "r", encoding="utf-8") as f:
                logs = list(csv.DictReader(f))

        ipnl = sum(float(t["PnL"]) for t in logs if t["Currency"] == "₹")
        upnl = sum(float(t["PnL"]) for t in logs if t["Currency"] == "$")
        ocnt = sum(1 for t in logs if t["Status"] == "OPEN")
        wins = sum(1 for t in logs if "WIN" in t["Status"])
        clsd = sum(1 for t in logs if "WIN" in t["Status"] or "LOSS" in t["Status"])
        wrate = f"{(wins/clsd*100):.1f}%" if clsd > 0 else "N/A"
        def_sym = "RELIANCE.NS" if "RELIANCE.NS" in cpay else (list(cpay.keys())[0] if cpay else "")

        cards_html = f"""
        <div class="card"><h4>India Paper P&L</h4><div class="val {'win' if ipnl>=0 else 'loss'}">₹{ipnl:+,.2f}</div></div>
        <div class="card"><h4>US / Crypto Paper P&L</h4><div class="val {'win' if upnl>=0 else 'loss'}">${upnl:+,.2f}</div></div>
        <div class="card"><h4>Active Open Trades</h4><div class="val">{ocnt}</div></div>
        <div class="card"><h4>Strategy Win Rate</h4><div class="val">{wrate}</div></div>"""

        tables_html = ""
        for c, items in ctop.items():
            tables_html += f"<h2>{titles.get(c, c)} (Top {len(items)})</h2><table><thead><tr><th>Rank</th><th>Symbol</th><th>Live Price</th><th>Change</th><th>SMA 20</th><th>RSI (14)</th><th>Volume</th><th>Signal</th><th>Stop Loss</th><th>Target</th></tr></thead><tbody>"
            for i, r in enumerate(items, 1):
                cls = "buy" if "BUY" in r["signal"] else "wait"
                vcls = "vol-hot" if "HIGH" in r["vol"] else ""
                tables_html += f"<tr onclick=\"selectChart('{r['symbol']}')\"><td>#{i}</td><td><b>{r['symbol']}</b></td><td>{r['price']}</td><td>{r['change']}</td><td>{r['sma20']}</td><td>{r['rsi']}</td><td class='{vcls}'>{r['vol']}</td><td class='{cls}'>{r['signal']}</td><td>{r['sl']}</td><td>{r['target']}</td></tr>"
            tables_html += "</tbody></table>"

        ledger_html = ""
        for t in reversed(logs):
            st = t["Status"]
            cls = "win" if "WIN" in st or float(t["PnL"]) > 0 else ("loss" if "LOSS" in st or float(t["PnL"]) < 0 else "wait")
            ledger_html += f"<tr onclick=\"selectChart('{t['Symbol']}')\"><td>{t['Date']}</td><td><b>{t['Symbol']}</b></td><td>{t['Currency']}{t['Entry_Price']}</td><td>{t['Qty']}</td><td>{t['Currency']}{t['Stop_Loss']}</td><td>{t['Currency']}{t['Target']}</td><td>{t['Currency']}{t['Current_Price']}</td><td class='{cls}'>{st}</td><td class='{cls}'>{t['Currency']}{t['PnL']}</td></tr>"

        skills_html = "".join([f"<div class='skill-card'><b>{k}</b><pre>{v}</pre></div>" for k, v in sk_cache.items()])
        alert_msg = "🚨 NEW PRO SIGNAL TRIGGERED! Check Paper Trading Ledger below!" if alrt else f"Monitoring {len(avalid)} Top Assets | Open Trades: {ocnt} | Last Sync: {now} (Zero-Blink Active)"

        payload = {
            "meta": f"Updated: <b>{now}</b> | India Cap: <b>₹{cfg['india_capital_inr']:,}</b> | US Cap: <b>${cfg['us_capital_usd']:,}</b> | Risk: <b>{cfg['risk_per_trade_pct']}%</b> | Cost: <b>₹0</b>",
            "alert_msg": alert_msg,
            "cards_html": cards_html,
            "tables_html": tables_html,
            "ledger_html": ledger_html,
            "skills_html": skills_html,
            "charts": cpay,
            "symbols": sorted(cpay.keys()),
            "def_sym": def_sym,
            "beep": alrt
        }
        with open("live_data.js", "w", encoding="utf-8") as f:
            f.write("window.applyLiveUpdate(" + json.dumps(payload) + ");")

        print(f"[{now}] Silent Sync in {round(time.time()-t0,2)}s | INR P&L: ₹{ipnl:+.2f} | USD P&L: ${upnl:+.2f}")
        time.sleep(REFRESH_SECONDS)