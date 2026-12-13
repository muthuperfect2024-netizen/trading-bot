import json
import os
from datetime import datetime

BASE_DIR = r"C:\TradingBot\day-trader-skill-main"
LEDGER_FILE = os.path.join(BASE_DIR, "paper_trades.json")

def ensure_ledger():
    if not os.path.exists(LEDGER_FILE):
        with open(LEDGER_FILE, "w", encoding="utf-8") as f:
            json.dump([], f)

if __name__ == "__main__":
    ensure_ledger()
