import time, subprocess, sys, os, threading, http.server, socketserver
BASE_DIR = r"C:\TradingBot\day-trader-skill-main"
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
def srv():
    os.chdir(BASE_DIR); socketserver.TCPServer.allow_reuse_address = True
    with socketserver.TCPServer(("127.0.0.1", 8000), Q) as h: h.serve_forever()
def run(p):
    if os.path.exists(p): subprocess.Popen([sys.executable, p], creationflags=subprocess.CREATE_NO_WINDOW, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
if __name__ == "__main__":
    threading.Thread(target=srv, daemon=True).start(); c = 0
    while True:
        if c % 3 == 0: run(os.path.join(BASE_DIR, "market_feed.py"))
        if c % 4320 == 0:
            for s in ["topic_scanner.py", "topic_mapper.py", "topic_notifier.py"]: run(os.path.join(BASE_DIR, s)); time.sleep(3)
        c += 1; time.sleep(5)
