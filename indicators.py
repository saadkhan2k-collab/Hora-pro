"""
╔══════════════════════════════════════════════════════╗
║   INDICATORS ENGINE                                  ║
║   RSI · EMA · MACD · Bollinger Bands · Volume        ║
╚══════════════════════════════════════════════════════╝
"""

from typing import List, Dict, Optional
import math


# ══════════════════════════════════════════════
#  HELPER
# ══════════════════════════════════════════════

def safe_div(a: float, b: float, fallback: float = 0.0) -> float:
    return a / b if b != 0 else fallback


# ══════════════════════════════════════════════
#  RSI — Relative Strength Index (14 period)
# ══════════════════════════════════════════════

def calc_rsi(closes: List[float], period: int = 14) -> float:
    """
    RSI 0-100.
    >70 = overbought (short signal)
    <30 = oversold (long signal)
    """
    if len(closes) < period + 1:
        return 50.0

    deltas = [closes[i] - closes[i - 1] for i in range(1, len(closes))]
    gains  = [max(d, 0) for d in deltas]
    losses = [abs(min(d, 0)) for d in deltas]

    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period

    for i in range(period, len(gains)):
        avg_gain = (avg_gain * (period - 1) + gains[i]) / period
        avg_loss = (avg_loss * (period - 1) + losses[i]) / period

    if avg_loss == 0:
        return 100.0
    rs  = avg_gain / avg_loss
    rsi = 100 - (100 / (1 + rs))
    return round(rsi, 2)


def rsi_signal(rsi: float) -> Dict:
    """RSI se signal aur score nikalna."""
    if rsi >= 80:
        return {"sig": "SHORT", "strength": "STRONG", "score": -30,
                "reason": f"RSI {rsi:.1f} — extreme overbought 🔴"}
    if rsi >= 70:
        return {"sig": "SHORT", "strength": "WEAK",   "score": -15,
                "reason": f"RSI {rsi:.1f} — overbought 🟡"}
    if rsi <= 20:
        return {"sig": "LONG",  "strength": "STRONG", "score": 30,
                "reason": f"RSI {rsi:.1f} — extreme oversold 🟢"}
    if rsi <= 30:
        return {"sig": "LONG",  "strength": "WEAK",   "score": 15,
                "reason": f"RSI {rsi:.1f} — oversold 🟡"}
    if 45 <= rsi <= 55:
        return {"sig": "WAIT",  "strength": "",        "score": 0,
                "reason": f"RSI {rsi:.1f} — neutral ⚪"}
    if rsi > 55:
        return {"sig": "LONG",  "strength": "WEAK",   "score": 8,
                "reason": f"RSI {rsi:.1f} — bullish zone 📈"}
    return         {"sig": "SHORT", "strength": "WEAK",   "score": -8,
                "reason": f"RSI {rsi:.1f} — bearish zone 📉"}


# ══════════════════════════════════════════════
#  EMA — Exponential Moving Average
# ══════════════════════════════════════════════

def calc_ema(closes: List[float], period: int) -> List[float]:
    """EMA list return karta hai."""
    if len(closes) < period:
        return []
    k    = 2 / (period + 1)
    ema  = [sum(closes[:period]) / period]
    for price in closes[period:]:
        ema.append(price * k + ema[-1] * (1 - k))
    return ema


def ema_signal(closes: List[float]) -> Dict:
    """
    EMA 9 / 21 / 50 crossover signal.
    9 > 21 > 50 = strong bull
    9 < 21 < 50 = strong bear
    """
    ema9  = calc_ema(closes, 9)
    ema21 = calc_ema(closes, 21)
    ema50 = calc_ema(closes, 50)

    if not ema9 or not ema21 or not ema50:
        return {"sig": "WAIT", "strength": "", "score": 0,
                "reason": "EMA — data kam hai ⚪", "ema9": 0, "ema21": 0, "ema50": 0}

    e9, e21, e50 = ema9[-1], ema21[-1], ema50[-1]
    price = closes[-1]

    # Golden cross / Death cross detection
    prev_e9  = ema9[-2]  if len(ema9)  > 1 else e9
    prev_e21 = ema21[-2] if len(ema21) > 1 else e21

    golden_cross = prev_e9 < prev_e21 and e9 > e21
    death_cross  = prev_e9 > prev_e21 and e9 < e21

    if golden_cross:
        return {"sig": "LONG",  "strength": "STRONG", "score": 25,
                "reason": f"EMA Golden Cross! 9>{21} ✨", "ema9": e9, "ema21": e21, "ema50": e50}
    if death_cross:
        return {"sig": "SHORT", "strength": "STRONG", "score": -25,
                "reason": f"EMA Death Cross! 9<{21} 💀", "ema9": e9, "ema21": e21, "ema50": e50}

    if e9 > e21 > e50 and price > e9:
        return {"sig": "LONG",  "strength": "STRONG", "score": 20,
                "reason": f"EMA 9>21>50 — strong uptrend 🚀", "ema9": e9, "ema21": e21, "ema50": e50}
    if e9 < e21 < e50 and price < e9:
        return {"sig": "SHORT", "strength": "STRONG", "score": -20,
                "reason": f"EMA 9<21<50 — strong downtrend ⚠️", "ema9": e9, "ema21": e21, "ema50": e50}
    if e9 > e21:
        return {"sig": "LONG",  "strength": "WEAK",   "score": 10,
                "reason": f"EMA 9>21 — weak uptrend 📈", "ema9": e9, "ema21": e21, "ema50": e50}
    if e9 < e21:
        return {"sig": "SHORT", "strength": "WEAK",   "score": -10,
                "reason": f"EMA 9<21 — weak downtrend 📉", "ema9": e9, "ema21": e21, "ema50": e50}

    return {"sig": "WAIT", "strength": "", "score": 0,
            "reason": "EMA mixed signals ⚪", "ema9": e9, "ema21": e21, "ema50": e50}


# ══════════════════════════════════════════════
#  MACD — Moving Average Convergence Divergence
# ══════════════════════════════════════════════

def calc_macd(closes: List[float],
              fast: int = 12, slow: int = 26, signal: int = 9) -> Dict:
    """MACD line, signal line, histogram."""
    ema_fast = calc_ema(closes, fast)
    ema_slow = calc_ema(closes, slow)

    if not ema_fast or not ema_slow:
        return {"macd": 0, "signal": 0, "hist": 0}

    # Align lengths
    diff = len(ema_fast) - len(ema_slow)
    macd_line = [ema_fast[i + diff] - ema_slow[i] for i in range(len(ema_slow))]

    signal_line = calc_ema(macd_line, signal)
    if not signal_line:
        return {"macd": macd_line[-1] if macd_line else 0, "signal": 0, "hist": 0}

    # Align
    diff2 = len(macd_line) - len(signal_line)
    histogram = [macd_line[i + diff2] - signal_line[i] for i in range(len(signal_line))]

    return {
        "macd":   macd_line[-1],
        "signal": signal_line[-1],
        "hist":   histogram[-1],
        "prev_hist": histogram[-2] if len(histogram) > 1 else histogram[-1],
    }


def macd_signal(closes: List[float]) -> Dict:
    """MACD se signal."""
    m = calc_macd(closes)
    macd_val = m["macd"]
    sig_val  = m["signal"]
    hist     = m["hist"]
    prev_h   = m["prev_hist"]

    # Crossover detection
    bullish_cross = prev_h < 0 and hist > 0
    bearish_cross = prev_h > 0 and hist < 0

    if bullish_cross:
        return {"sig": "LONG",  "strength": "STRONG", "score": 22,
                "reason": f"MACD bullish crossover! hist turned positive ✅",
                "macd": macd_val, "signal": sig_val, "hist": hist}
    if bearish_cross:
        return {"sig": "SHORT", "strength": "STRONG", "score": -22,
                "reason": f"MACD bearish crossover! hist turned negative ❌",
                "macd": macd_val, "signal": sig_val, "hist": hist}
    if macd_val > sig_val and hist > 0:
        return {"sig": "LONG",  "strength": "WEAK",   "score": 10,
                "reason": f"MACD > signal — bullish momentum 📈",
                "macd": macd_val, "signal": sig_val, "hist": hist}
    if macd_val < sig_val and hist < 0:
        return {"sig": "SHORT", "strength": "WEAK",   "score": -10,
                "reason": f"MACD < signal — bearish momentum 📉",
                "macd": macd_val, "signal": sig_val, "hist": hist}

    return {"sig": "WAIT", "strength": "", "score": 0,
            "reason": "MACD neutral ⚪",
            "macd": macd_val, "signal": sig_val, "hist": hist}


# ══════════════════════════════════════════════
#  BOLLINGER BANDS
# ══════════════════════════════════════════════

def calc_bollinger(closes: List[float], period: int = 20, std_dev: float = 2.0) -> Dict:
    """Upper, middle, lower bands + %B."""
    if len(closes) < period:
        return {"upper": 0, "middle": 0, "lower": 0, "pct_b": 0.5, "bandwidth": 0}

    recent = closes[-period:]
    middle = sum(recent) / period
    variance = sum((x - middle) ** 2 for x in recent) / period
    std = math.sqrt(variance)

    upper = middle + std_dev * std
    lower = middle - std_dev * std
    pct_b = safe_div(closes[-1] - lower, upper - lower, 0.5)
    bandwidth = safe_div(upper - lower, middle, 0)

    return {
        "upper":     round(upper, 6),
        "middle":    round(middle, 6),
        "lower":     round(lower, 6),
        "pct_b":     round(pct_b, 3),
        "bandwidth": round(bandwidth, 4),
    }


def bollinger_signal(closes: List[float]) -> Dict:
    """Bollinger Bands se signal."""
    bb = calc_bollinger(closes)
    price  = closes[-1]
    pct_b  = bb["pct_b"]
    bw     = bb["bandwidth"]

    if pct_b < 0:
        return {"sig": "LONG",  "strength": "STRONG", "score": 25,
                "reason": f"Price below lower band — extreme oversold 🟢 (%B={pct_b:.2f})",
                **bb}
    if pct_b > 1:
        return {"sig": "SHORT", "strength": "STRONG", "score": -25,
                "reason": f"Price above upper band — extreme overbought 🔴 (%B={pct_b:.2f})",
                **bb}
    if pct_b < 0.1:
        return {"sig": "LONG",  "strength": "WEAK",   "score": 12,
                "reason": f"Price near lower band — oversold zone 📈 (%B={pct_b:.2f})",
                **bb}
    if pct_b > 0.9:
        return {"sig": "SHORT", "strength": "WEAK",   "score": -12,
                "reason": f"Price near upper band — overbought zone 📉 (%B={pct_b:.2f})",
                **bb}
    if 0.4 <= pct_b <= 0.6:
        return {"sig": "WAIT",  "strength": "",        "score": 0,
                "reason": f"Price mid-band — no edge ⚪ (%B={pct_b:.2f})",
                **bb}
    if pct_b > 0.6:
        return {"sig": "LONG",  "strength": "WEAK",   "score": 5,
                "reason": f"Price upper half — mild bullish 📈 (%B={pct_b:.2f})",
                **bb}
    return     {"sig": "SHORT", "strength": "WEAK",   "score": -5,
                "reason": f"Price lower half — mild bearish 📉 (%B={pct_b:.2f})",
                **bb}


# ══════════════════════════════════════════════
#  VOLUME ANALYSIS
# ══════════════════════════════════════════════

def volume_signal(volumes: List[float], closes: List[float]) -> Dict:
    """
    Volume spike detection.
    Agar volume avg se 2x+ hai aur price upar gaya = bullish breakout
    Agar volume avg se 2x+ hai aur price neeche gaya = bearish breakdown
    """
    if len(volumes) < 10 or len(closes) < 2:
        return {"sig": "WAIT", "strength": "", "score": 0,
                "reason": "Volume — insufficient data ⚪",
                "ratio": 1.0, "avg_vol": 0, "cur_vol": 0}

    avg_vol = sum(volumes[-20:]) / min(len(volumes), 20)
    cur_vol = volumes[-1]
    ratio   = safe_div(cur_vol, avg_vol, 1.0)
    price_up = closes[-1] > closes[-2]

    if ratio >= 3.0:
        if price_up:
            return {"sig": "LONG",  "strength": "STRONG", "score": 25,
                    "reason": f"Volume spike {ratio:.1f}x avg — bullish breakout! 🚀",
                    "ratio": ratio, "avg_vol": avg_vol, "cur_vol": cur_vol}
        else:
            return {"sig": "SHORT", "strength": "STRONG", "score": -25,
                    "reason": f"Volume spike {ratio:.1f}x avg — bearish breakdown! ⚠️",
                    "ratio": ratio, "avg_vol": avg_vol, "cur_vol": cur_vol}
    if ratio >= 2.0:
        if price_up:
            return {"sig": "LONG",  "strength": "WEAK",   "score": 12,
                    "reason": f"High volume {ratio:.1f}x avg — buying pressure 📈",
                    "ratio": ratio, "avg_vol": avg_vol, "cur_vol": cur_vol}
        else:
            return {"sig": "SHORT", "strength": "WEAK",   "score": -12,
                    "reason": f"High volume {ratio:.1f}x avg — selling pressure 📉",
                    "ratio": ratio, "avg_vol": avg_vol, "cur_vol": cur_vol}
    if ratio < 0.5:
        return {"sig": "WAIT",  "strength": "",        "score": -3,
                "reason": f"Low volume {ratio:.1f}x avg — weak move ⚪",
                "ratio": ratio, "avg_vol": avg_vol, "cur_vol": cur_vol}

    return {"sig": "WAIT", "strength": "", "score": 0,
            "reason": f"Normal volume {ratio:.1f}x avg ⚪",
            "ratio": ratio, "avg_vol": avg_vol, "cur_vol": cur_vol}


# ══════════════════════════════════════════════
#  PRICE ACTION — Engulfing, Support/Resistance
# ══════════════════════════════════════════════

def price_action_signal(opens: List[float], highs: List[float],
                         lows: List[float], closes: List[float]) -> Dict:
    """Simple candlestick patterns."""
    if len(closes) < 3:
        return {"sig": "WAIT", "strength": "", "score": 0, "reason": "Price action — data kam ⚪"}

    # Bullish engulfing
    if (closes[-2] < opens[-2] and          # previous red candle
        closes[-1] > opens[-1] and          # current green candle
        opens[-1] < closes[-2] and          # opens below prev close
        closes[-1] > opens[-2]):            # closes above prev open
        return {"sig": "LONG",  "strength": "STRONG", "score": 15,
                "reason": "Bullish engulfing candle! 🕯️🟢"}

    # Bearish engulfing
    if (closes[-2] > opens[-2] and
        closes[-1] < opens[-1] and
        opens[-1] > closes[-2] and
        closes[-1] < opens[-2]):
        return {"sig": "SHORT", "strength": "STRONG", "score": -15,
                "reason": "Bearish engulfing candle! 🕯️🔴"}

    # Hammer (bullish reversal)
    body   = abs(closes[-1] - opens[-1])
    lower_wick = min(closes[-1], opens[-1]) - lows[-1]
    upper_wick = highs[-1] - max(closes[-1], opens[-1])
    if lower_wick > body * 2 and upper_wick < body * 0.5 and closes[-1] > opens[-1]:
        return {"sig": "LONG",  "strength": "WEAK", "score": 8,
                "reason": "Hammer candle — potential reversal 🔨"}

    # Shooting star (bearish reversal)
    if upper_wick > body * 2 and lower_wick < body * 0.5 and closes[-1] < opens[-1]:
        return {"sig": "SHORT", "strength": "WEAK", "score": -8,
                "reason": "Shooting star — potential reversal ⭐"}

    return {"sig": "WAIT", "strength": "", "score": 0,
            "reason": "No strong candle pattern ⚪"}
