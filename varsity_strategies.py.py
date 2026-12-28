import pandas as pd
import numpy as np

class VarsityAnalyzer:
    """
    Zerodha Varsity (@varsitybyzerodha) Technical & Options Analysis Module:
    1. Single Candlestick Patterns (Marubozu, Paper Umbrella/Hammer, Shooting Star)
    2. Options Payoff & Breakeven Calculator (Long Call / Short Call)
    """

    @staticmethod
    def detect_candlestick_patterns(df: pd.DataFrame) -> dict:
        if df is None or len(df) < 2:
            return {"pattern": "NONE", "signal": "NEUTRAL", "confidence": 0}

        last = df.iloc[-1]
        open_p = float(last['Open'])
        high_p = float(last['High'])
        low_p = float(last['Low'])
        close_p = float(last['Close'])

        total_range = high_p - low_p
        if total_range == 0:
            return {"pattern": "DOJI_FLAT", "signal": "NEUTRAL", "confidence": 0}

        body = abs(close_p - open_p)
        upper_shadow = high_p - max(open_p, close_p)
        lower_shadow = min(open_p, close_p) - low_p

        body_pct = body / total_range
        upper_pct = upper_shadow / total_range
        lower_pct = lower_shadow / total_range

        # 1. Marubozu
        if body_pct >= 0.85:
            if close_p > open_p:
                return {"pattern": "BULLISH_MARUBOZU", "signal": "STRONG_BUY", "confidence": 90}
            else:
                return {"pattern": "BEARISH_MARUBOZU", "signal": "STRONG_SELL", "confidence": 90}

        # 2. Paper Umbrella / Hammer
        if lower_shadow >= (2 * body) and upper_pct <= 0.10 and body_pct > 0.05:
            return {"pattern": "PAPER_UMBRELLA_HAMMER", "signal": "BULLISH_REVERSAL", "confidence": 80}

        # 3. Shooting Star
        if upper_shadow >= (2 * body) and lower_pct <= 0.10 and body_pct > 0.05:
            return {"pattern": "SHOOTING_STAR", "signal": "BEARISH_REVERSAL", "confidence": 80}

        return {"pattern": "STANDARD", "signal": "NEUTRAL", "confidence": 50}

    @staticmethod
    def calculate_option_payoff(spot_price: float, strike_price: float, premium: float, lot_size: int = 1, option_type: str = "LONG_CALL") -> dict:
        if option_type == "LONG_CALL":
            breakeven = strike_price + premium
            intrinsic_value = max(0.0, spot_price - strike_price)
            pnl_per_share = intrinsic_value - premium
            max_loss = premium * lot_size
            status = "IN_PROFIT" if spot_price > breakeven else ("ITM_RECOVERING" if spot_price > strike_price else "OUT_OF_MONEY")
        elif option_type == "SHORT_CALL":
            breakeven = strike_price + premium
            intrinsic_value = max(0.0, spot_price - strike_price)
            pnl_per_share = premium - intrinsic_value
            max_loss = "UNLIMITED"
            status = "IN_PROFIT" if spot_price < breakeven else "LOSS_ZONE"
        else:
            return {"error": "Unsupported option_type"}

        return {
            "strategy": option_type,
            "strike": strike_price,
            "breakeven": round(breakeven, 2),
            "current_pnl_total": round(pnl_per_share * lot_size, 2),
            "max_loss": max_loss,
            "status": status
        }