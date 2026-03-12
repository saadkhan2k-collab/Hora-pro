"""
╔══════════════════════════════════════════════════════╗
║   SIGNAL COMBINER                                    ║
║   Sare indicators ka weighted combination            ║
╚══════════════════════════════════════════════════════╝

Weights (total = 100):
  RSI              → 20 pts  (momentum)
  EMA crossover    → 20 pts  (trend)
  MACD             → 18 pts  (momentum shift)
  Bollinger Bands  → 15 pts  (volatility)
  Volume           → 15 pts  (conviction)
  Price Action     → 7 pts   (candle patterns)
  Hora Filter      → 5 pts   (timing multiplier)
"""

from typing import List, Dict, Optional
from indicators import (
    calc_rsi, rsi_signal,
    ema_signal, macd_signal,
    bollinger_signal, volume_signal,
    price_action_signal,
)
from hora_engine import get_hora, get_next_shubh

# ── Weights ────────────────────────────────────────────
WEIGHTS = {
    "rsi":      20,
    "ema":      20,
    "macd":     18,
    "bollinger":15,
    "volume":   15,
    "price_action": 7,
    "hora":     5,
}

# Max raw score each indicator can give (for normalization)
MAX_SCORES = {
    "rsi":           30,
    "ema":           25,
    "macd":          22,
    "bollinger":     25,
    "volume":        25,
    "price_action":  15,
}


def normalize(raw: float, max_raw: float, weight: float) -> float:
    """Raw score ko weight ke andar normalize karta hai."""
    if max_raw == 0:
        return 0
    return (raw / max_raw) * weight


def combine_signals(
    opens:   List[float],
    highs:   List[float],
    lows:    List[float],
    closes:  List[float],
    volumes: List[float],
    fg_index: Optional[int] = None,   # Fear & Greed 0-100
) -> Dict:
    """
    Sare indicators combine karke final signal deta hai.
    Returns comprehensive signal dict.
    """

    if len(closes) < 30:
        return _insufficient_data()

    hora = get_hora()

    # ── Individual signals ────────────────────────────
    rsi_val  = calc_rsi(closes)
    rsi_s    = rsi_signal(rsi_val)
    ema_s    = ema_signal(closes)
    macd_s   = macd_signal(closes)
    bb_s     = bollinger_signal(closes)
    vol_s    = volume_signal(volumes, closes)
    pa_s     = price_action_signal(opens, highs, lows, closes)

    # ── Normalized weighted score ──────────────────────
    score = 0
    score += normalize(rsi_s["score"],    MAX_SCORES["rsi"],           WEIGHTS["rsi"])
    score += normalize(ema_s["score"],    MAX_SCORES["ema"],           WEIGHTS["ema"])
    score += normalize(macd_s["score"],   MAX_SCORES["macd"],          WEIGHTS["macd"])
    score += normalize(bb_s["score"],     MAX_SCORES["bollinger"],     WEIGHTS["bollinger"])
    score += normalize(vol_s["score"],    MAX_SCORES["volume"],        WEIGHTS["volume"])
    score += normalize(pa_s["score"],     MAX_SCORES["price_action"],  WEIGHTS["price_action"])

    # Fear & Greed bonus (optional)
    fg_bonus = 0
    fg_label = "N/A"
    if fg_index is not None:
        if fg_index <= 20:
            fg_bonus  =  4   # extreme fear = buy
            fg_label  = f"Extreme Fear ({fg_index}) — contrarian LONG 🟢"
        elif fg_index <= 35:
            fg_bonus  =  2
            fg_label  = f"Fear ({fg_index}) — slightly bullish 📈"
        elif fg_index >= 80:
            fg_bonus  = -4   # extreme greed = sell
            fg_label  = f"Extreme Greed ({fg_index}) — contrarian SHORT 🔴"
        elif fg_index >= 65:
            fg_bonus  = -2
            fg_label  = f"Greed ({fg_index}) — slightly bearish 📉"
        else:
            fg_label  = f"Neutral ({fg_index}) ⚪"
        score += fg_bonus

    # ── Hora multiplier ───────────────────────────────
    hora_bonus = 0
    if hora["trade"]:
        hora_bonus = hora["weight"] * WEIGHTS["hora"]   # 0.8-1.0 × 5
        score += hora_bonus
    else:
        # Ashubh: dampen signal (don't fully block, just reduce)
        score *= 0.5
        score -= WEIGHTS["hora"]  # penalty

    # Round to int, clamp -100 to +100
    final_score = max(-100, min(100, round(score)))

    # ── Final decision ────────────────────────────────
    decision = _score_to_decision(final_score, hora)

    # ── Indicator agreement count ──────────────────────
    all_sigs  = [rsi_s["sig"], ema_s["sig"], macd_s["sig"],
                 bb_s["sig"],  vol_s["sig"],  pa_s["sig"]]
    long_votes  = all_sigs.count("LONG")
    short_votes = all_sigs.count("SHORT")
    wait_votes  = all_sigs.count("WAIT")
    confluence  = max(long_votes, short_votes) / len(all_sigs) * 100

    # ── Confidence label ──────────────────────────────
    if confluence >= 83:   conf_label = "VERY HIGH 🔥"
    elif confluence >= 67: conf_label = "HIGH ✅"
    elif confluence >= 50: conf_label = "MEDIUM ⚠️"
    else:                  conf_label = "LOW ❌"

    return {
        "score":     final_score,
        "act":       decision["act"],
        "strength":  decision["strength"],
        "confidence":conf_label,
        "confluence":round(confluence, 1),
        "longVotes": long_votes,
        "shortVotes":short_votes,
        "waitVotes": wait_votes,

        # Individual indicators
        "indicators": {
            "rsi":        {**rsi_s,  "value": rsi_val},
            "ema":        ema_s,
            "macd":       macd_s,
            "bollinger":  bb_s,
            "volume":     vol_s,
            "priceAction":pa_s,
            "fearGreed":  {"score": fg_bonus, "label": fg_label,
                           "value": fg_index},
            "hora":       {**hora,   "score": round(hora_bonus, 1),
                           "nextShubh": get_next_shubh()},
        },

        "hora":       hora,
        "reason":     decision["reason"],
        "icon":       decision["icon"],
    }


def _score_to_decision(score: float, hora: Dict) -> Dict:
    ashubh = not hora["trade"]

    if ashubh:
        if score >= 40:
            return {"act": "WAIT", "strength": "STRONG_SIGNAL_ASHUBH", "icon": "⏸️",
                    "reason": f"Signal strong (score {score}) lekin hora ashubh ({hora['planet']}) — next shubh ka wait karo"}
        return {"act": "WAIT", "strength": "", "icon": "🚫",
                "reason": f"{hora['planet']} hora — trade avoid karo (score {score})"}

    if   score >= 70: return {"act": "LONG",  "strength": "STRONG", "icon": "🚀",
                               "reason": f"Very strong LONG confluence (score {score}/100)"}
    elif score >= 45: return {"act": "LONG",  "strength": "MODERATE","icon": "📈",
                               "reason": f"Moderate LONG signal (score {score}/100)"}
    elif score >= 25: return {"act": "LONG",  "strength": "WEAK",    "icon": "📈",
                               "reason": f"Weak LONG — small entry only (score {score}/100)"}
    elif score >= -25:return {"act": "WAIT",  "strength": "",         "icon": "⏸️",
                               "reason": f"Mixed signals — no clear direction (score {score}/100)"}
    elif score >= -45:return {"act": "SHORT", "strength": "WEAK",    "icon": "📉",
                               "reason": f"Weak SHORT — light exit (score {score}/100)"}
    elif score >= -70:return {"act": "SHORT", "strength": "MODERATE","icon": "📉",
                               "reason": f"Moderate SHORT signal (score {score}/100)"}
    else:             return  {"act": "SHORT", "strength": "STRONG",  "icon": "⚠️",
                               "reason": f"Very strong SHORT confluence (score {score}/100)"}


def _insufficient_data() -> Dict:
    hora = get_hora()
    return {
        "score": 0, "act": "WAIT", "strength": "NO_DATA",
        "confidence": "LOW ❌", "confluence": 0,
        "longVotes": 0, "shortVotes": 0, "waitVotes": 0,
        "indicators": {}, "hora": hora,
        "reason": "Insufficient OHLCV data (need 30+ candles)",
        "icon": "⏸️",
    }
