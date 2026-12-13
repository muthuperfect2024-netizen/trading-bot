import os, re, json

BASE_DIR = r"C:\TradingBot\day-trader-skill-main"
dash_path = os.path.join(BASE_DIR, "dashboard.html")
backup_path = os.path.join(BASE_DIR, "dashboard_backup.html")

source_file = backup_path if os.path.exists(backup_path) else dash_path
with open(source_file, "r", encoding="utf-8", errors="ignore") as f:
    html = f.read()

html = re.sub(r'<div id="etf-bonds-panel".*?</body>', '</body>', html, flags=re.DOTALL | re.IGNORECASE)
html = re.sub(r'<!-- SEPARATE ETF & BONDS.*?<!-- END SEPARATE ETF & BONDS -->', '', html, flags=re.DOTALL)

with open(os.path.join(BASE_DIR, "etf_data.json"), "r", encoding="utf-8") as f:
    etf_json_str = json.dumps(json.load(f))
with open(os.path.join(BASE_DIR, "bond_data.json"), "r", encoding="utf-8") as f:
    bond_json_str = json.dumps(json.load(f))

separate_panels = f'''
<!-- SEPARATE ETF & BONDS -->
<div id="separate-etf-bond-wrapper" style="margin:18px 0; display:grid; grid-template-columns: 1fr 1fr; gap:16px; font-family:Segoe UI,sans-serif;">
  <div style="background:#0f172a; border:1px solid #0284c7; border-radius:8px; padding:14px; color:#f8fafc;">
    <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
      <strong style="color:#38bdf8; font-size:15px;">1. ETF Live Watchlist &amp; Paper Trades</strong>
      <span style="background:#0369a1; color:#fff; font-size:11px; padding:2px 8px; border-radius:4px;">ETF ONLY</span>
    </div>
    <table style="width:100%; border-collapse:collapse; font-size:12.5px; text-align:left;">
      <thead>
        <tr style="background:#1d4ed8; color:#fff;">
          <th style="padding:7px;">Ticker</th>
          <th style="padding:7px;">ETF Name</th>
          <th style="padding:7px;">Entry</th>
          <th style="padding:7px;">Qty</th>
          <th style="padding:7px;">Current</th>
          <th style="padding:7px;">P&amp;L</th>
        </tr>
      </thead>
      <tbody id="only-etf-tbody"></tbody>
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
          <th style="padding:7px;">Ticker</th>
          <th style="padding:7px;">Bond / G-Sec</th>
          <th style="padding:7px;">Yield</th>
          <th style="padding:7px;">Entry</th>
          <th style="padding:7px;">Current</th>
          <th style="padding:7px;">P&amp;L</th>
        </tr>
      </thead>
      <tbody id="only-bond-tbody"></tbody>
    </table>
  </div>
</div>

<script>
(function(){{
  const defaultEtfs = {etf_json_str};
  const defaultBonds = {bond_json_str};

  function renderTables(etfs, bonds) {{
    const etfBody = document.getElementById('only-etf-tbody');
    const bondBody = document.getElementById('only-bond-tbody');
    if (etfBody) {{
      etfBody.innerHTML = etfs.map(e => `
        <tr style="border-bottom:1px solid #1e293b;">
          <td style="padding:7px; color:#38bdf8;"><strong>${{e.ticker}}</strong></td>
          <td style="padding:7px;">${{e.name}}</td>
          <td style="padding:7px;">${{Number(e.entry).toFixed(2)}}</td>
          <td style="padding:7px;">${{e.qty}}</td>
          <td style="padding:7px;">${{Number(e.current).toFixed(2)}}</td>
          <td style="padding:7px; color:#4ade80; font-weight:bold;">${{e.pnl}}</td>
        </tr>`).join('');
    }}
    if (bondBody) {{
      bondBody.innerHTML = bonds.map(b => `
        <tr style="border-bottom:1px solid #1e293b;">
          <td style="padding:7px; color:#34d399;"><strong>${{b.ticker}}</strong></td>
          <td style="padding:7px;">${{b.name}}</td>
          <td style="padding:7px;"><span style="background:#064e3b; color:#6ee7b7; padding:2px 6px; border-radius:4px; font-size:11px;">${{b.yield_rate}}</span></td>
          <td style="padding:7px;">${{Number(b.entry).toFixed(2)}}</td>
          <td style="padding:7px;">${{Number(b.current).toFixed(2)}}</td>
          <td style="padding:7px; color:#4ade80; font-weight:bold;">${{b.pnl}}</td>
        </tr>`).join('');
    }}
  }}

  renderTables(defaultEtfs, defaultBonds);

  setInterval(async () => {{
    try {{
      const [r1, r2] = await Promise.all([
        fetch('etf_data.json?_=' + Date.now()),
        fetch('bond_data.json?_=' + Date.now())
      ]);
      if (r1.ok && r2.ok) {{
        renderTables(await r1.json(), await r2.json());
      }}
    }} catch (err) {{}}
  }}, 5000);
}})();
</script>
<!-- END SEPARATE ETF & BONDS -->
'''

pattern = re.compile(r'(<[^>]+>[^<]*Paper Trading Report)', re.IGNORECASE)
if pattern.search(html):
    html = pattern.sub(separate_panels + r'\1', html, count=1)
else:
    html = re.sub(r'(<body[^>]*>)', r'\1' + separate_panels, html, count=1, flags=re.IGNORECASE)

with open(dash_path, "w", encoding="utf-8") as f:
    f.write(html)

print("SUCCESS: Separate ETF & Bond tables injected cleanly!")
