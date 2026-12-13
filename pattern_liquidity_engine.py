import numpy as np
import pandas as pd
import yfinance as yf

def detect_all_72_patterns(df):
    """Scans OHLC dataframe for all 72 Single, Double, Triple, and Gap/Window Candlestick Patterns."""
    if df is None or len(df) < 6:
        return "None", "NEUTRAL"

    o = df['Open'].values
    h = df['High'].values
    l = df['Low'].values
    c = df['Close'].values

    body = np.abs(c - o)
    rng = np.where((h - l) == 0, 1e-9, h - l)
    upper = h - np.maximum(o, c)
    lower = np.minimum(o, c) - l
    bull = c > o
    bear = c < o
    avg_body = np.mean(body[-10:]) if len(body) >= 10 else np.mean(body)
    avg_body = max(avg_body, 1e-9)

    found_bull = []
    found_bear = []
    found_neut = []

    i = -1  # Latest completed/live candle
    p1 = -2 # Previous 1
    p2 = -3 # Previous 2
    p3 = -4 # Previous 3
    p4 = -5 # Previous 4

    # Trend context (last 5 candles)
    uptrend = c[p1] > c[p4]
    downtrend = c[p1] < c[p4]

    # --- 1. SINGLE CANDLESTICK PATTERNS (1-18) ---
    is_doji = body[i] <= 0.1 * rng[i]
    if is_doji:
        if body[i] == 0 and upper[i] == 0 and lower[i] == 0:
            found_neut.append("Four Price Doji")
        elif lower[i] > 2 * upper[i] and upper[i] <= 0.1 * rng[i]:
            found_bull.append("Dragonfly Doji")
        elif upper[i] > 2 * lower[i] and lower[i] <= 0.1 * rng[i]:
            found_bear.append("Gravestone Doji")
        elif upper[i] > 0.35 * rng[i] and lower[i] > 0.35 * rng[i]:
            found_neut.append("Long-Legged Doji")
            found_neut.append("Rickshaw Man")
        else:
            found_neut.append("Doji")

    if upper[i] > 0.35 * rng[i] and lower[i] > 0.35 * rng[i] and body[i] < 0.25 * rng[i]:
        found_neut.append("High Wave Candle")
    elif body[i] < 0.3 * rng[i] and upper[i] > body[i] and lower[i] > body[i]:
        found_neut.append("Spinning Top")

    if lower[i] >= 2 * body[i] and upper[i] <= 0.15 * rng[i] and body[i] > 0.05 * rng[i]:
        if downtrend:
            found_bull.append("Hammer")
        elif uptrend:
            found_bear.append("Hanging Man")

    if upper[i] >= 2 * body[i] and lower[i] <= 0.15 * rng[i] and body[i] > 0.05 * rng[i]:
        if downtrend:
            found_bull.append("Inverted Hammer")
        elif uptrend:
            found_bear.append("Shooting Star")

    if body[i] >= 0.85 * rng[i]:
        found_neut.append("Marubozu")
        if bull[i]:
            found_bull.append("Bullish Marubozu")
        elif bear[i]:
            found_bear.append("Bearish Marubozu")

    if bull[i] and lower[i] <= 0.05 * rng[i] and body[i] > 1.2 * avg_body:
        found_bull.append("Belt Hold (Bull)")
    if bear[i] and upper[i] <= 0.05 * rng[i] and body[i] > 1.2 * avg_body:
        found_bear.append("Belt Hold (Bear)")

    if bull[i] and body[i] > 1.5 * avg_body:
        found_bull.append("Long White Candle")
    if bear[i] and body[i] > 1.5 * avg_body:
        found_bear.append("Long Black Candle")

    # --- 2. DOUBLE CANDLESTICK PATTERNS (19-40) ---
    if bear[p1] and bull[i] and o[i] <= c[p1] and c[i] >= o[p1] and body[i] > body[p1]:
        found_bull.append("Bullish Engulfing")
    if bull[p1] and bear[i] and o[i] >= c[p1] and c[i] <= o[p1] and body[i] > body[p1]:
        found_bear.append("Bearish Engulfing")

    if bear[p1] and bull[i] and o[i] > c[p1] and c[i] < o[p1] and body[i] < body[p1]:
        if is_doji:
            found_bull.append("Harami Cross (Bull)")
        else:
            found_bull.append("Bullish Harami")
    if bull[p1] and bear[i] and o[i] < c[p1] and c[i] > o[p1] and body[i] < body[p1]:
        if is_doji:
            found_bear.append("Harami Cross (Bear)")
        else:
            found_bear.append("Bearish Harami")

    mid_p1 = (o[p1] + c[p1]) / 2.0
    if bear[p1] and bull[i] and o[i] < l[p1] and c[i] > mid_p1 and c[i] < o[p1]:
        found_bull.append("Piercing Line")
    if bull[p1] and bear[i] and o[i] > h[p1] and c[i] < mid_p1 and c[i] > o[p1]:
        found_bear.append("Dark Cloud Cover")

    if abs(l[i] - l[p1]) <= 0.08 * rng[i] and downtrend:
        found_bull.append("Tweezer Bottom")
    if abs(h[i] - h[p1]) <= 0.08 * rng[i] and uptrend:
        found_bear.append("Tweezer Top")

    if bear[p1] and bear[i] and abs(c[i] - c[p1]) <= 0.05 * rng[i]:
        found_bull.append("Matching Low")
    if bull[p1] and bull[i] and abs(c[i] - c[p1]) <= 0.05 * rng[i]:
        found_bear.append("Matching High")

    if bear[p1] and bear[i] and o[i] < o[p1] and c[i] > c[p1] and downtrend:
        found_bull.append("Homing Pigeon")
    if bull[p1] and bull[i] and o[i] > o[p1] and c[i] < c[p1] and uptrend:
        found_bear.append("Descending Hawk")

    if bear[p2] and bull[p1] and bear[i] and abs(c[i] - c[p2]) <= 0.08 * rng[i]:
        found_bull.append("Stick Sandwich")

    if bear[p1] and bull[i] and o[i] > o[p1] and upper[p1] == 0 and lower[i] == 0:
        found_bull.append("Kicking Pattern")
        found_bull.append("Bullish Kicker")
    if bull[p1] and bear[i] and o[i] < o[p1] and lower[p1] == 0 and upper[i] == 0:
        found_bear.append("Kicking Pattern")
        found_bear.append("Bearish Kicker")

    if bear[p1] and bull[i] and abs(c[i] - c[p1]) <= 0.05 * rng[i] and o[i] < l[p1]:
        found_bull.append("Counterattack Lines (Bull)")
    if bull[p1] and bear[i] and abs(c[i] - c[p1]) <= 0.05 * rng[i] and o[i] > h[p1]:
        found_bear.append("Counterattack Lines (Bear)")

    if bear[p1] and bull[i] and o[i] < l[p1]:
        if abs(c[i] - l[p1]) <= 0.05 * rng[i]:
            found_bear.append("On-Neck Pattern")
        elif abs(c[i] - c[p1]) <= 0.08 * rng[i]:
            found_bear.append("In-Neck Pattern")
        elif c[i] > c[p1] and c[i] < mid_p1:
            found_bear.append("Thrusting Pattern")

    if bear[p1] and bull[i] and abs(o[i] - o[p1]) <= 0.05 * rng[i] and uptrend:
        found_bull.append("Separating Lines (Bull)")
    if bull[p1] and bear[i] and abs(o[i] - o[p1]) <= 0.05 * rng[i] and downtrend:
        found_bear.append("Separating Lines (Bear)")

    # --- 3. TRIPLE & MULTI CANDLESTICK PATTERNS (41-62) ---
    small_p1 = body[p1] < 0.35 * avg_body
    if bear[p2] and small_p1 and bull[i] and c[i] > (o[p2] + c[p2]) / 2.0:
        if body[p1] <= 0.1 * rng[p1]:
            found_bull.append("Morning Doji Star")
        else:
            found_bull.append("Morning Star")

    if bull[p2] and small_p1 and bear[i] and c[i] < (o[p2] + c[p2]) / 2.0:
        if body[p1] <= 0.1 * rng[p1]:
            found_bear.append("Evening Doji Star")
        else:
            found_bear.append("Evening Star")

    if bull[p2] and bull[p1] and bull[i] and c[i] > c[p1] > c[p2]:
        if body[i] < body[p1] < body[p2]:
            found_bear.append("Advance Block")
        elif body[i] < 0.4 * body[p1]:
            found_bear.append("Deliberation Pattern")
            found_bear.append("Stalled Pattern")
        else:
            found_bull.append("Three White Soldiers")

    if bear[p2] and bear[p1] and bear[i] and c[i] < c[p1] < c[p2]:
        found_bear.append("Three Black Crows")

    if bear[p2] and bull[p1] and bull[i] and c[p1] < o[p2] and o[p1] > c[p2] and c[i] > o[p2]:
        found_bull.append("Three Inside Up")
    if bull[p2] and bear[p1] and bear[i] and c[p1] > o[p2] and o[p1] < c[p2] and c[i] < o[p2]:
        found_bear.append("Three Inside Down")

    if bear[p2] and bull[p1] and bull[i] and c[p1] > o[p2] and o[p1] < c[p2] and c[i] > c[p1]:
        found_bull.append("Three Outside Up")
    if bull[p2] and bear[p1] and bear[i] and c[p1] < o[p2] and o[p1] > c[p2] and c[i] < c[p1]:
        found_bear.append("Three Outside Down")

    if bull[p4] and bear[p3] and bear[p2] and bear[p1] and bull[i] and c[i] > c[p4] and l[p1] > l[p4]:
        found_bull.append("Rising Three Methods")
    if bear[p4] and bull[p3] and bull[p2] and bull[p1] and bear[i] and c[i] < c[p4] and h[p1] < h[p4]:
        found_bear.append("Falling Three Methods")

    if (body[p1] <= 0.1 * rng[p1]) and ((l[p1] > h[p2] and l[p1] > h[i]) or (h[p1] < l[p2] and h[p1] < l[i])):
        found_neut.append("Abandoned Baby")

    if (body[p2] <= 0.1 * rng[p2]) and (body[p1] <= 0.1 * rng[p1]) and is_doji:
        found_neut.append("Tri-Star")

    if bull[p2] and bear[p1] and bear[i] and o[p1] > c[p2] and o[i] > o[p1] and c[i] < c[p1]:
        found_bear.append("Upside Gap Two Crows")

    if bull[p2] and bull[p1] and bear[i] and o[p1] > c[p2] and c[i] < o[p1] and c[i] > c[p2]:
        found_bull.append("Upside Tasuki Gap")
    if bear[p2] and bear[p1] and bull[i] and o[p1] < c[p2] and c[i] > o[p1] and c[i] < c[p2]:
        found_bear.append("Downside Tasuki Gap")

    if bear[p3] and bear[p2] and bear[p1] and bear[i] and l[i] < l[p1] and h[i] > h[p1]:
        found_bull.append("Concealing Baby Swallow")

    if bear[p2] and bear[p1] and bear[i] and lower[p2] > body[p2] and body[i] < body[p1] < body[p2] and downtrend:
        found_bull.append("Three Stars in the South")

    # --- 4. GAPS, WINDOWS & ISLAND REVERSALS (63-72) ---
    gap_up = l[i] > h[p1]
    gap_down = h[i] < l[p1]

    if gap_up:
        found_bull.append("Gap Up")
        found_bull.append("Rising Window")
        if h[p1] < l[p2]:
            found_bull.append("Island Reversal")
            found_bull.append("Bullish Island Reversal")
        elif downtrend:
            found_bull.append("Breakaway Pattern")
        elif uptrend and c[p1] > c[p3]:
            found_bull.append("Runaway Gap")

    if gap_down:
        found_bear.append("Gap Down")
        found_bear.append("Falling Window")
        if l[p1] > h[p2]:
            found_bear.append("Island Reversal")
            found_bear.append("Bearish Island Reversal")
        elif uptrend:
            found_bear.append("Breakaway Pattern")
        elif downtrend and c[p1] < c[p3]:
            found_bear.append("Exhaustion Gap")

    all_found = found_bull + found_bear + found_neut
    if not all_found:
        return "None", "NEUTRAL"

    # Prioritize strongest actionable pattern
    if found_bull and len(found_bull) >= len(found_bear):
        return ", ".join(dict.fromkeys(found_bull[:2])), "BULLISH"
    elif found_bear:
        return ", ".join(dict.fromkeys(found_bear[:2])), "BEARISH"
    else:
        return ", ".join(dict.fromkeys(found_neut[:2])), "NEUTRAL"


def analyze_mtf_and_liquidity(symbol, df_daily):
    """Evaluates Multi-Timeframe alignment (15m, 1h, 1D) and Liquidity Sweep/Pool."""
    # 1. Liquidity Zone & Sweep Check on Daily/Recent swings
    liq_status = "Normal Liq"
    if df_daily is not None and len(df_daily) >= 15:
        recent_high = df_daily['High'].iloc[-15:-1].max()
        recent_low = df_daily['Low'].iloc[-15:-1].min()
        last_high = df_daily['High'].iloc[-1]
        last_low = df_daily['Low'].iloc[-1]
        last_close = df_daily['Close'].iloc[-1]
        vol_avg = df_daily['Volume'].iloc[-15:-1].mean()
        last_vol = df_daily['Volume'].iloc[-1]

        if last_low < recent_low and last_close > recent_low:
            liq_status = "SSL Sweep (Bull Liq)"
        elif last_high > recent_high and last_close < recent_high:
            liq_status = "BSL Sweep (Bear Liq)"
        elif last_vol > 1.5 * vol_avg:
            liq_status = "High Liq Pool"

    # 2. Multi-Timeframe Alignment (15m + 1h + 1D)
    tf_score = 0
    tf_tags = []
    for tf, period in [("15m", "5d"), ("1h", "1mo")]:
        try:
            sub = yf.download(symbol, period=period, interval=tf, progress=False, auto_adjust=True)
            if isinstance(sub.columns, pd.MultiIndex):
                sub.columns = sub.columns.get_level_values(0)
            if len(sub) >= 20:
                ema20 = sub['Close'].ewm(span=20).mean().iloc[-1]
                if sub['Close'].iloc[-1] > ema20:
                    tf_score += 1
                    tf_tags.append(f"{tf}:UP")
                else:
                    tf_score -= 1
                    tf_tags.append(f"{tf}:DN")
        except Exception:
            pass

    if df_daily is not None and len(df_daily) >= 20:
        ema20_d = df_daily['Close'].ewm(span=20).mean().iloc[-1]
        if df_daily['Close'].iloc[-1] > ema20_d:
            tf_score += 1
            tf_tags.append("1D:UP")
        else:
            tf_score -= 1
            tf_tags.append("1D:DN")

    tf_summary = " | ".join(tf_tags) if tf_tags else "1D Active"
    if tf_score >= 2:
        tf_summary += " (Bull MTF)"
    elif tf_score <= -2:
        tf_summary += " (Bear MTF)"

    return tf_summary, liq_status