import json
import os
import urllib.request

BASE_DIR = r"C:\TradingBot\day-trader-skill-main"
STRATEGY_STATE = os.path.join(BASE_DIR, "active_strategy_rules.json")
NOTIFIED_DB = os.path.join(BASE_DIR, "notified_topics.json")
NTFY_TOPIC = "Start_Trading_Bot0526"

def send_ntfy(title, message):
    try:
        url = f"https://ntfy.sh/{NTFY_TOPIC}"
        req = urllib.request.Request(
            url,
            data=message.encode("utf-8"),
            headers={
                "Title": title,
                "Priority": "default",
                "Tags": "chart_with_upwards_trend,books"
            },
            method="POST"
        )
        urllib.request.urlopen(req, timeout=10)
    except Exception:
        pass

def notify_new_topics():
    if not os.path.exists(STRATEGY_STATE):
        return

    with open(STRATEGY_STATE, "r", encoding="utf-8") as f:
        rules = json.load(f)

    seen = set()
    if os.path.exists(NOTIFIED_DB):
        with open(NOTIFIED_DB, "r", encoding="utf-8") as f:
            seen = set(json.load(f))

    new_items = []
    for skill in ["trader-options", "trader-priceaction", "trader-playbooks"]:
        for entry in rules.get(skill, []):
            uid = f"{entry['source']}:{entry['topic']}"
            if uid not in seen:
                seen.add(uid)
                new_items.append(f"[{skill}] {entry['source']}: {entry['topic']}")

    if new_items:
        summary = "\n".join(new_items[:5])
        if len(new_items) > 5:
            summary += f"\n...and {len(new_items) - 5} more topics added."
        send_ntfy(f"New Trading Topics Added ({len(new_items)})", summary)

        with open(NOTIFIED_DB, "w", encoding="utf-8") as f:
            json.dump(list(seen), f, indent=2, ensure_ascii=False)

if __name__ == "__main__":
    notify_new_topics()
