import urllib.request
import re
import json
import xml.etree.ElementTree as ET
from datetime import datetime

YOUTUBE_CHANNELS = [
    ("Elearnmarkets", "https://www.youtube.com/@Elearnmarkets"),
    ("PowerOfStocks", "https://www.youtube.com/@POWEROFSTOCKSBySubasish"),
    ("CARachanaRanade", "https://www.youtube.com/@CARachanaRanade"),
    ("SMBCapital", "https://www.youtube.com/@SMBCapital")
]

LOG_FILE = r"C:\TradingBot\day-trader-skill-main\background_updates.log"
TOPICS_DB = r"C:\TradingBot\day-trader-skill-main\learned_topics.json"

def get_channel_id(handle_url):
    req = urllib.request.Request(handle_url, headers={'User-Agent': 'Mozilla/5.0'})
    html = urllib.request.urlopen(req, timeout=15).read().decode('utf-8', errors='ignore')
    match = re.search(r'"channelId":"(UC[a-zA-Z0-9_-]{22})"', html)
    return match.group(1) if match else None

def scan_sources():
    results = []
    # 1. Scan Zerodha Varsity Modules
    try:
        req = urllib.request.Request("https://zerodha.com/varsity/", headers={'User-Agent': 'Mozilla/5.0'})
        html = urllib.request.urlopen(req, timeout=15).read().decode('utf-8', errors='ignore')
        modules = re.findall(r'<h4[^>]*>(.*?)</h4>', html)
        clean_mods = [re.sub(r'<.*?>', '', m).strip() for m in modules if len(m.strip()) > 3]
        results.append({"source": "Zerodha Varsity", "topics": clean_mods[:6]})
    except Exception as e:
        results.append({"source": "Zerodha Varsity", "error": str(e)})

    # 2. Scan Exact Latest YouTube Videos via RSS
    for name, url in YOUTUBE_CHANNELS:
        try:
            cid = get_channel_id(url)
            if cid:
                rss_url = f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}"
                xml_data = urllib.request.urlopen(rss_url, timeout=15).read()
                root = ET.fromstring(xml_data)
                ns = {'atom': 'http://www.w3.org/2005/Atom'}
                titles = [entry.find('atom:title', ns).text for entry in root.findall('atom:entry', ns)[:5]]
                results.append({"source": name, "latest_videos": titles})
        except Exception as e:
            results.append({"source": name, "error": str(e)})

    with open(TOPICS_DB, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(f"[{datetime.now()}] Updated Real Video Topics: {json.dumps(results, ensure_ascii=False)}\n")

if __name__ == "__main__":
    scan_sources()
