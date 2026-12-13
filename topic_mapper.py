import json
import os
from datetime import datetime

BASE_DIR = r"C:\TradingBot\day-trader-skill-main"
TOPICS_DB = os.path.join(BASE_DIR, "learned_topics.json")
STRATEGY_STATE = os.path.join(BASE_DIR, "active_strategy_rules.json")

KEYWORD_MAP = {
    "trader-options": ["option", "oi", "pcr", "iv", "greeks", "expiry", "nifty", "banknifty", "hedging"],
    "trader-priceaction": ["price action", "ema", "support", "resistance", "breakout", "ta", "technical", "candle", "trend"],
    "trader-playbooks": ["orb", "gap", "rvol", "momentum", "intraday", "scalp", "volume", "bubble", "halt"]
}

def map_topics_to_skills():
    if not os.path.exists(TOPICS_DB):
        return
    with open(TOPICS_DB, "r", encoding="utf-8") as f:
        data = json.load(f)

    active_rules = {
        "last_updated": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "trader-options": [],
        "trader-priceaction": [],
        "trader-playbooks": []
    }

    for entry in data:
        items = entry.get("latest_videos", []) + entry.get("topics", [])
        for title in items:
            t_lower = title.lower()
            for skill, keywords in KEYWORD_MAP.items():
                if any(kw in t_lower for kw in keywords):
                    active_rules[skill].append({"source": entry["source"], "topic": title})

    with open(STRATEGY_STATE, "w", encoding="utf-8") as f:
        json.dump(active_rules, f, indent=2, ensure_ascii=False)

if __name__ == "__main__":
    map_topics_to_skills()
