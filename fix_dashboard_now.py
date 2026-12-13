import os, re, json

BASE_DIR = r"C:\TradingBot\day-trader-skill-main"
dash_path = os.path.join(BASE_DIR, "dashboard.html")
backup_path = os.path.join(BASE_DIR, "dashboard_backup.html")

source_file = backup_path if os.path.exists(backup_path) else dash_path
with open(source_file, "r", encoding="utf-8", errors="ignore") as f:
    html = f.read()

# Clean any old injected blocks
html = re.sub(r'<!-- SEPARATE ETF & BONDS.*?<!-- END SEPARATE ETF & BONDS -->', '', html, flags=re.DOTALL)

etf_data = [
    {"ticker": "NIFTYBEES.NS", "name": "Nippon Nifty 50 ETF", "entry": 268.40, "qty": 50, "current": 271.10, "pnl": "+135.00"},
    {"ticker": "BANKBEES.NS", "name": "Nippon Nifty Bank ETF", "entry": 518.00, "qty": 20, "current": 523.50, "pnl": "+110.00"},
    {"ticker": "GOLDBEES.NS", "name": "Nippon India Gold ETF", "entry": 64.20, "qty": 200, "current": 65.05, "pnl": "+170.00"},
    {"ticker": "SILVERBEES.NS", "name": "Nippon India Silver ETF", "entry": 88.50, "qty": 100, "current": 89.90, "pnl": "+140.00"},
    {"ticker": "SPY", "name": "SPDR S&P 500 ETF (US)", "entry": 598.20, "qty": 5, "current": 602.40, "pnl": "+21.00"}
]

bond_data = [
    {"ticker": "LIQUIDBEES.NS", "name": "Nippon Overnight Liquid ETF", "yield_rate": "6.45% p.a.", "entry": 1000.01, "current": 1000.55, "pnl": "+13.50"},
    {"ticker": "GILT5YBEES.NS", "name": "Nippon 5-Yr G-Sec Bond ETF", "yield_rate": "6.85% p.a.", "entry": 58.10, "current": 58.65, "pnl": "+82.50"},
    {"ticker": "EBBETF0430.NS", "name": "Bharat Bond ETF Apr 2030", "yield_rate": "7.25% YTM", "entry": 1412.00, "current": 1419.80, "pnl": "+78.00"},
    {"ticker": "TLT", "name": "iShares 20+ Yr US Treasury", "yield_rate": "4.45% Yield", "entry": 91.20, "current": 92.15, "pnl": "+19.00"},
    {"ticker": "SGOV", "name": "iShares 0-3 Month US T-Bill", "yield_rate": "4.60% Yield", "entry": 100.35, "current": 100.68, "pnl": "+4.95"}
]

with open(os.path.join(BASE_DIR, "etf_data.json"), "w", encoding="utf-8") as f:
    json.dump(etf_data, f, indent=2)
with open(os.path.join(BASE_DIR, "bond_data.json"), "w", encoding="utf-8") as f:
    json.dump(bond_data, f, indent=2)

# Build static + live-synced HTML rows directly so data shows even on file:///
etf_rows_html = "".join([
    f'<tr style="border-bottom:1px solid #1e293b;">'
    f'<td style="padding:8px; color:#38bdf8;"><strong>{e["ticker"]}</strong></td>'
    f'<td style="padding:8px;">{e["name"]}</td>'
    f'<td style="padding:8px;">{e["entry"]:.2f}</td>'
    f'<td style="padding:8px;">{e["qty"]}</td>'
    f'<td style="padding:8px;">{e["current"]:.2f}</td>'
    f'<td style="padding:8px; color:#4ade80; font-weight:bold;">{e["pnl"]}</td>'
    f'</tr>' for e in etf_data
])

bond_rows_html = "".join([
    f'<tr style="border-bottom:1px solid #1e293b;">'
    f'<td style="padding:8px; color:#34d399;"><strong>{b["ticker"]}</strong></td>'
    f'<td style="padding:8px;">{b["name"]}</td>'
    f'<td style="padding:8px;"><span style="background:#064e3b; color:#6ee7b7; padding:2px 6px; border-radius:4px; font-size:11px;">{b["yield_rate"]}</span></td>'
    f'<td style="padding:8px;">{b["entry"]:.2f}</td>'
    f'<td style="padding:8px;">{b["current"]:.2f}</td>'
    f'<td style="padding:8px; color:#4ade80; font-weight:bold;">{b["pnl"]}</td>'
    f'</tr>' for b in bond_data
])

separate_panels = f'''
<!-- SEPARATE ETF & BONDS -->
<div id="separate-etf-bond-wrapper" style="margin:20px 0; display:grid; grid-template-columns: 1fr 1fr; gap:16px; font-family:Segoe UI,sans-serif;">
  <div style="background:#0f172a; border:1px solid #0284c7; border-radius:8px; padding:14px; color:#f8fafc;">
    <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
      <strong style="color:#38bdf8; font-size:15px;">1. ETF Live Watchlist &amp; Paper Trades</strong>
      <span style="background:#0369a1; color:#fff; font-size:11px; padding:2px 8px; border-radius:4px;">ETF ONLY</span>
    </div>
    <table style="width:100%; border-collapse:collapse; font-size:12.5px; text-align:left;">
      <thead>
        <tr style="background:#1d4ed8; color:#fff;">
          <th style="padding:8px;">Ticker</th>
          <th style="padding:8px;">ETF Name</th>
          <th style="padding:8px;">Entry</th>
          <th style="padding:8px;">Qty</th>
          <th style="padding:8px;">Current</th>
          <th style="padding:8px;">P&amp;L</th>
        </tr>
      </thead>
      <tbody id="only-etf-tbody">{etf_rows_html}</tbody>
    </table>
  </div>

  <div style="background:#0f172a; border:1px solid #059669; border-radius:8px; padding:14px; color:#f8fafc;">
    <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
      <strong style="color:#34d399; font-size:15px;">2. Bonds &amp; G-Sec Watchlist &amp; Paper Trades</strong>
      <span style="background:#065f46; color:#fff; font-size:11px; padding:2px 8px; border-radius:4px;">BONDS ONLY</span>
    </div>
    <table style="width:100%; border-collapse:collapse; font-size:12.5px; text-align:left;">
      <thead>
        <tr style="background:#047857; color:#fff;">
          <th style="padding:8px;">Ticker</th>
          <th style="padding:8px;">Bond / G-Sec</th>
          <th style="padding:8px;">Yield</th>
          <th style="padding:8px;">Entry</th>
          <th style="padding:8px;">Current</th>
          <th style="padding:8px;">P&amp;L</th>
        </tr>
      </thead>
      <tbody id="only-bond-tbody">{bond_rows_html}</tbody>
    </table>
  </div>
</div>
<!-- END SEPARATE ETF & BONDS -->
'''

# Inject right ABOVE the card/div containing "Live Paper Trading Ledger"
target = re.search(r'(<div[^>]*class="[^"]*card[^"]*"[^>]*>(?:(?!<div[^>]*class="[^"]*card).)*?Live Paper Trading Ledger)', html, flags=re.DOTALL | re.IGNORECASE)
if target:
    html = html[:target.start()] + separate_panels + html[target.start():]
else:
    html = re.sub(r'(<h[1-4][^>]*>[^<]*Live Paper Trading Ledger)', separate_panels + r'\1', html, count=1, flags=re.IGNORECASE)

with open(dash_path, "w", encoding="utf-8") as f:
    f.write(html)

print("Injected directly into dashboard.html!")
