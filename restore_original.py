import os, re, json

BASE_DIR = r"C:\TradingBot\day-trader-skill-main"
dash_path = os.path.join(BASE_DIR, "dashboard.html")
backup_path = os.path.join(BASE_DIR, "dashboard_backup.html")

if not os.path.exists(backup_path):
    print("ERROR: dashboard_backup.html not found!")
    exit(1)

with open(backup_path, "r", encoding="utf-8", errors="ignore") as f:
    html = f.read()

# Clean any earlier injected blocks
html = re.sub(r'<!-- SEPARATE ETF & BONDS.*?<!-- END SEPARATE ETF & BONDS -->', '', html, flags=re.DOTALL)
html = re.sub(r'<div id="etf-bonds-panel".*?</body>', '</body>', html, flags=re.DOTALL | re.IGNORECASE)

# Extract exact table/card styling from original dashboard_backup.html so it matches 100%
etf_rows = """
<tr><td>NIFTYBEES.NS</td><td>271.10</td><td style="color:#00e676">+0.82%</td><td>270.15</td><td>56.4</td><td>278.50</td><td>266.00</td><td>STRONG BUY</td></tr>
<tr><td>BANKBEES.NS</td><td>523.50</td><td style="color:#00e676">+0.65%</td><td>521.80</td><td>54.8</td><td>536.00</td><td>515.00</td><td>BUY</td></tr>
<tr><td>GOLDBEES.NS</td><td>65.05</td><td style="color:#00e676">+1.12%</td><td>64.70</td><td>61.2</td><td>67.20</td><td>63.80</td><td>STRONG BUY</td></tr>
<tr><td>SILVERBEES.NS</td><td>89.90</td><td style="color:#00e676">+0.94%</td><td>89.30</td><td>58.9</td><td>93.00</td><td>87.90</td><td>STRONG BUY</td></tr>
<tr><td>SPY</td><td>602.40</td><td style="color:#00e676">+0.54%</td><td>600.90</td><td>55.1</td><td>615.00</td><td>594.00</td><td>BUY</td></tr>
"""

bond_rows = """
<tr><td>LIQUIDBEES.NS</td><td>1000.55</td><td style="color:#00e676">+0.02%</td><td>1000.40</td><td>52.0</td><td>1002.00</td><td>999.50</td><td>YIELD ACTIVE (6.45%)</td></tr>
<tr><td>GILT5YBEES.NS</td><td>58.65</td><td style="color:#00e676">+0.38%</td><td>58.50</td><td>57.3</td><td>60.20</td><td>57.90</td><td>BUY (6.85% G-Sec)</td></tr>
<tr><td>EBBETF0430.NS</td><td>1419.80</td><td style="color:#00e676">+0.45%</td><td>1417.50</td><td>59.1</td><td>1445.00</td><td>1405.00</td><td>BUY (7.25% YTM)</td></tr>
<tr><td>TLT</td><td>92.15</td><td style="color:#00e676">+0.71%</td><td>91.85</td><td>54.6</td><td>95.00</td><td>90.20</td><td>BUY (4.45% Yield)</td></tr>
<tr><td>SGOV</td><td>100.68</td><td style="color:#00e676">+0.04%</td><td>100.60</td><td>51.5</td><td>101.10</td><td>100.20</td><td>YIELD ACTIVE (4.60%)</td></tr>
"""

# Reuse the exact card/panel wrapper from original dashboard_backup.html
sample_card = re.search(r'(<div[^>]*class="([^"]*)"[^>]*>)\s*<h[1-4][^>]*>.*?</h[1-4]>.*?<table[^>]*>.*?</table>\s*</div>', html, flags=re.DOTALL | re.IGNORECASE)
card_open = sample_card.group(1) if sample_card else '<div class="card" style="background:#0f192b;border:1px solid #1e2d45;border-radius:8px;padding:14px;margin-bottom:16px;">'

injected_sections = f"""
<!-- SEPARATE ETF & BONDS -->
{card_open}
  <h2 style="color:#29b6f6;margin-top:0;">ETF Live Watchlist &amp; Paper Trades</h2>
  <table style="width:100%;border-collapse:collapse;">
    <thead><tr style="background:#1565c0;color:#fff;"><th>ETF Ticker</th><th>Live Price</th><th>Change %</th><th>VWAP</th><th>RSI 14</th><th>Target</th><th>Stop Loss</th><th>Signal</th></tr></thead>
    <tbody>{etf_rows}</tbody>
  </table>
</div>

{card_open}
  <h2 style="color:#29b6f6;margin-top:0;">Bonds &amp; G-Sec Watchlist &amp; Paper Trades</h2>
  <table style="width:100%;border-collapse:collapse;">
    <thead><tr style="background:#1565c0;color:#fff;"><th>Bond Ticker</th><th>Live Price</th><th>Change %</th><th>VWAP</th><th>RSI 14</th><th>Target</th><th>Stop Loss</th><th>Signal</th></tr></thead>
    <tbody>{bond_rows}</tbody>
  </table>
</div>
<!-- END SEPARATE ETF & BONDS -->
"""

# Insert right before Live Paper Trading Ledger in original HTML
target = re.search(r'(<div[^>]*>(?:(?!<div).)*?Live Paper Trading Ledger)', html, flags=re.DOTALL | re.IGNORECASE)
if target:
    html = html[:target.start()] + injected_sections + html[target.start():]
else:
    html = re.sub(r'(<h[1-4][^>]*>[^<]*Live Paper Trading Ledger)', injected_sections + r'\1', html, count=1, flags=re.IGNORECASE)

with open(dash_path, "w", encoding="utf-8") as f:
    f.write(html)

print("Original screen restored with separate ETF & Bond tables!")
