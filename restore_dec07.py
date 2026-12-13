import os
import json

BASE_DIR = r"C:\TradingBot\day-trader-skill-main"
ARCHIVE_FILE = os.path.join(BASE_DIR, "ledger_30days_archive.json")

dec07_trades = [
    {"date": "2026-12-07", "symbol": "META", "entry": 656.14, "qty": 7, "stop_loss": 643.01, "target": 682.38, "current": 625.70, "status": "SL HIT (LOSS)", "pnl": -213.08},
    {"date": "2026-12-07", "symbol": "TCS.BO", "entry": 2660.00, "qty": 18, "stop_loss": 2606.80, "target": 2766.40, "current": 2546.00, "status": "SL HIT (LOSS)", "pnl": -2052.00},
    {"date": "2026-12-07", "symbol": "HCLTECH.BO", "entry": 1510.00, "qty": 33, "stop_loss": 1479.80, "target": 1570.40, "current": 1438.50, "status": "SL HIT (LOSS)", "pnl": -2359.50},
    {"date": "2026-12-07", "symbol": "INFY.NS", "entry": 1221.90, "qty": 40, "stop_loss": 1197.46, "target": 1270.78, "current": 1171.30, "status": "SL HIT (LOSS)", "pnl": -2024.00},
    {"date": "2026-12-07", "symbol": "TCS.NS", "entry": 2664.60, "qty": 18, "stop_loss": 2611.31, "target": 2771.18, "current": 2546.00, "status": "SL HIT (LOSS)", "pnl": -2134.80},
    {"date": "2026-12-07", "symbol": "HCLTECH.NS", "entry": 1512.00, "qty": 33, "stop_loss": 1481.76, "target": 1572.48, "current": 1438.80, "status": "SL HIT (LOSS)", "pnl": -2415.60},
    {"date": "2026-12-07", "symbol": "TECHM.NS", "entry": 963.05, "qty": 51, "stop_loss": 943.79, "target": 1001.57, "current": 913.90, "status": "SL HIT (LOSS)", "pnl": -2506.65},
    {"date": "2026-12-07", "symbol": "HINDALCO.NS", "entry": 925.90, "qty": 54, "stop_loss": 907.38, "target": 962.94, "current": 925.90, "status": "OPEN", "pnl": 0.00}
]

existing = []
if os.path.exists(ARCHIVE_FILE):
    try:
        with open(ARCHIVE_FILE, "r", encoding="utf-8") as f:
            existing = json.load(f)
    except Exception:
        existing = []

merged = {}
for r in dec07_trades + existing:
    dt = str(r.get("date") or "")[:10]
    sym = str(r.get("symbol") or "")
    entry = round(float(r.get("entry") or 0), 2)
    merged[f"{dt}_{sym}_{entry}"] = r

sorted_all = sorted(merged.values(), key=lambda x: str(x.get("date") or ""), reverse=True)
with open(ARCHIVE_FILE, "w", encoding="utf-8") as f:
    json.dump(sorted_all, f, indent=2)

print(f"Restored 2026-12-07 trades! Total records in archive: {len(sorted_all)}")
