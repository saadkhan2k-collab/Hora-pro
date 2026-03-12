"""
╔══════════════════════════════════════════════════════╗
║   JAGANNATH HORA PRO — Main Server                   ║
║   FastAPI + Multi-Indicator + Telegram               ║
╚══════════════════════════════════════════════════════╝

Endpoints:
  GET /           — server status
  GET /prices     — live prices
  GET /signals    — full multi-indicator signals
  GET /signal/{sym} — single coin detail
  GET /hora       — current hora info
  GET /test-telegram — test alert
"""

import asyncio
import os
from datetime import datetime
from typing import Optional

from dotenv import load_dotenv
load_dotenv("config.env")

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from data_fetcher  import fetch_all_ohlcv, fetch_current_prices, fetch_fear_greed, COINS
from signal_engine import combine_signals
from hora_engine   import get_hora, get_next_shubh, get_next_horas
from telegram_alerts import (
    send_signal_alert, send_startup_message,
    send_hora_change_alert, send_test_alert,
)

REFRESH_SECONDS = int(os.getenv("REFRESH_SECONDS", "60"))
PORT            = int(os.getenv("PORT", "8000"))

# ══════════════════════════════════════════════
#  IN-MEMORY STORE
# ══════════════════════════════════════════════
store = {
    "ohlcv":        {},   # sym → {opens, highs, lows, closes, volumes}
    "prices":       {},   # sym → {price, h1, h24, d7, ...}
    "signals":      {},   # sym → full signal dict
    "fear_greed":   None,
    "prev_signals": {},   # for change detection
    "prev_hora":    None,
    "fetched_at":   None,
    "ohlcv_at":     None,
    "error":        None,
    "cycle":        0,
}

# ══════════════════════════════════════════════
#  REFRESH LOOP
# ══════════════════════════════════════════════

async def refresh_loop():
    # Wait 2s for server to fully start
    await asyncio.sleep(2)

    # Send startup Telegram message
    await send_startup_message(len(COINS))

    ohlcv_refresh_every = 5   # OHLCV har 5th cycle mein (5 min)

    while True:
        try:
            store["cycle"] += 1
            now_str = datetime.now().strftime("%H:%M:%S")
            print(f"\n[{now_str}] === Cycle {store['cycle']} ===")

            # ── Current prices (every cycle) ────────────────
            print(f"[{now_str}] Fetching current prices...")
            prices = await fetch_current_prices()
            if prices:
                store["prices"] = prices

            # ── Fear & Greed (every cycle) ───────────────────
            fg = await fetch_fear_greed()
            if fg is not None:
                store["fear_greed"] = fg
                print(f"[{now_str}] Fear & Greed: {fg}")

            # ── OHLCV (every 5 cycles = 5 min) ──────────────
            if store["cycle"] % ohlcv_refresh_every == 1:
                print(f"[{now_str}] Fetching OHLCV data (1h candles)...")
                ohlcv = await fetch_all_ohlcv(COINS, interval="1h", limit=100)
                fetched = sum(1 for v in ohlcv.values() if v)
                print(f"[{now_str}] OHLCV fetched: {fetched}/{len(COINS)} coins")
                store["ohlcv"]    = ohlcv
                store["ohlcv_at"] = datetime.now().isoformat()

            # ── Compute signals ──────────────────────────────
            print(f"[{now_str}] Computing signals...")
            new_signals = {}

            for sym in COINS:
                ohlcv = store["ohlcv"].get(sym)
                price = store["prices"].get(sym, {})

                if ohlcv and len(ohlcv["closes"]) >= 30:
                    sig = combine_signals(
                        opens   = ohlcv["opens"],
                        highs   = ohlcv["highs"],
                        lows    = ohlcv["lows"],
                        closes  = ohlcv["closes"],
                        volumes = ohlcv["volumes"],
                        fg_index= store["fear_greed"],
                    )
                else:
                    # No OHLCV — use only price change data
                    sig = _simple_signal(price)

                sig["price"]    = price.get("price", 0)
                sig["h1"]       = price.get("h1", 0)
                sig["h24"]      = price.get("h24", 0)
                sig["d7"]       = price.get("d7", 0)
                sig["sym"]      = sym
                sig["ohlcvSrc"] = ohlcv.get("source", "none") if ohlcv else "none"
                new_signals[sym] = sig

            store["signals"]    = new_signals
            store["fetched_at"] = datetime.now().isoformat()
            store["error"]      = None

            # ── Telegram: signal change alerts ──────────────
            await check_signal_changes(new_signals)

            # ── Telegram: hora change alert ──────────────────
            await check_hora_change()

            longs  = sum(1 for s in new_signals.values() if s["act"] == "LONG")
            shorts = sum(1 for s in new_signals.values() if s["act"] == "SHORT")
            print(f"[{now_str}] ✅ Done — LONG:{longs} SHORT:{shorts} WAIT:{len(COINS)-longs-shorts}")

        except Exception as e:
            store["error"] = str(e)
            print(f"[ERROR] {e}")

        await asyncio.sleep(REFRESH_SECONDS)


def _simple_signal(price: dict) -> dict:
    """OHLCV na hone par simple price-change based signal."""
    from signal_engine import _score_to_decision
    from hora_engine   import get_hora, get_next_shubh
    from indicators    import calc_rsi

    h1  = price.get("h1", 0)
    h24 = price.get("h24", 0)
    d7  = price.get("d7", 0)

    s = 0
    s += 45 if h1>3 else 30 if h1>1.5 else 15 if h1>0.3 else 0 if h1>-0.3 else -15 if h1>-1.5 else -30 if h1>-3 else -45
    s += 35 if h24>6 else 22 if h24>3 else 10 if h24>1 else 0 if h24>-1 else -10 if h24>-3 else -22 if h24>-6 else -35
    s += 20 if d7>15 else 12 if d7>7 else 5 if d7>2 else 0 if d7>-2 else -5 if d7>-7 else -12 if d7>-15 else -20
    s = max(-100, min(100, round(s)))

    hora = get_hora()
    if not hora["trade"]:
        s = round(s * 0.5) - 5

    s = max(-100, min(100, s))
    decision = _score_to_decision(s, hora)
    return {
        "score":      s,
        "act":        decision["act"],
        "strength":   decision["strength"],
        "confidence": "LOW ❌ (no OHLCV)",
        "confluence": 0,
        "longVotes":  0, "shortVotes": 0, "waitVotes": 0,
        "indicators": {},
        "hora":       hora,
        "reason":     decision["reason"] + " (price-change only)",
        "icon":       decision["icon"],
    }


async def check_signal_changes(new_signals: dict):
    """Signal change pe Telegram alert."""
    prev = store["prev_signals"]
    for sym, sig in new_signals.items():
        old_act = prev.get(sym, {}).get("act")
        new_act = sig["act"]
        if new_act == old_act:
            continue
        if new_act not in ("LONG", "SHORT"):
            continue
        # Only alert on MODERATE or STRONG signals
        if sig["strength"] not in ("STRONG", "MODERATE"):
            continue
        price_data = store["prices"].get(sym, {})
        print(f"  📣 Alert: {sym} {old_act} → {new_act} (score {sig['score']})")
        await send_signal_alert(sym, sig, price_data)
        await asyncio.sleep(0.3)

    store["prev_signals"] = {k: {"act": v["act"], "score": v["score"]}
                              for k, v in new_signals.items()}


async def check_hora_change():
    """Hora change hone par alert."""
    current = get_hora()
    prev    = store["prev_hora"]
    if prev and prev["planet"] != current["planet"]:
        print(f"  🔔 Hora changed: {prev['planet']} → {current['planet']}")
        await send_hora_change_alert(current)
    store["prev_hora"] = current


# ══════════════════════════════════════════════
#  FASTAPI
# ══════════════════════════════════════════════
app = FastAPI(
    title="Jagannath Hora Pro",
    description="Multi-indicator crypto trading signals with Vedic hora timing",
    version="2.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
async def startup():
    asyncio.create_task(refresh_loop())


@app.get("/")
async def root():
    return {
        "status":     "running",
        "version":    "2.0 Pro",
        "coins":      len(store["signals"]),
        "fetched_at": store["fetched_at"],
        "ohlcv_at":   store["ohlcv_at"],
        "fear_greed": store["fear_greed"],
        "error":      store["error"],
        "cycle":      store["cycle"],
    }


@app.get("/prices")
async def get_prices():
    if not store["prices"]:
        return JSONResponse({"ok": False, "error": "Prices not fetched yet"}, 503)
    return {
        "ok":        True,
        "data":      store["prices"],
        "count":     len(store["prices"]),
        "fetchedAt": store["fetched_at"],
        "source":    "CoinGecko",
    }


@app.get("/signals")
async def get_signals():
    hora = get_hora()
    ns   = get_next_shubh()
    next_horas = get_next_horas(12)

    # Summary
    longs  = [s for s in store["signals"].values() if s["act"] == "LONG"]
    shorts = [s for s in store["signals"].values() if s["act"] == "SHORT"]
    waits  = [s for s in store["signals"].values() if s["act"] == "WAIT"]

    # Sort by score
    sorted_signals = dict(
        sorted(store["signals"].items(),
               key=lambda x: x[1]["score"], reverse=True)
    )

    return {
        "ok":          True,
        "hora":        hora,
        "nextShubh":   ns,
        "nextHoras":   next_horas,
        "fearGreed":   store["fear_greed"],
        "summary": {
            "long":  len(longs),
            "short": len(shorts),
            "wait":  len(waits),
            "total": len(store["signals"]),
        },
        "topLong":  sorted(longs,  key=lambda x: x["score"],  reverse=True)[:3],
        "topShort": sorted(shorts, key=lambda x: x["score"])[:3],
        "signals":  sorted_signals,
        "fetchedAt":store["fetched_at"],
    }


@app.get("/signal/{sym}")
async def get_signal(sym: str):
    sym = sym.upper()
    if sym not in store["signals"]:
        raise HTTPException(404, f"{sym} not found")
    return {
        "ok":     True,
        "sym":    sym,
        "signal": store["signals"][sym],
        "price":  store["prices"].get(sym, {}),
    }


@app.get("/hora")
async def get_hora_info():
    return {
        "ok":        True,
        "current":   get_hora(),
        "nextShubh": get_next_shubh(),
        "next12":    get_next_horas(12),
    }


@app.get("/test-telegram")
async def test_telegram():
    await send_test_alert()
    return {"ok": True, "message": "Test alert bhej diya! Telegram check karo."}


# ══════════════════════════════════════════════
#  MAIN
# ══════════════════════════════════════════════
if __name__ == "__main__":
    import uvicorn

    tg = os.getenv("TELEGRAM_TOKEN", "")
    print("╔══════════════════════════════════════════════════╗")
    print("║   JAGANNATH HORA PRO SERVER                      ║")
    print(f"║   Port      : {PORT:<5}                              ║")
    print(f"║   Coins     : {len(COINS):<5}                              ║")
    print(f"║   Refresh   : {os.getenv('REFRESH_SECONDS','60')}s                             ║")
    print(f"║   Telegram  : {'✅ Configured' if tg else '❌ config.env mein daalo'}              ║")
    print(f"║   Indicators: RSI EMA MACD BB Volume F&G Hora    ║")
    print("╚══════════════════════════════════════════════════╝")
    print(f"\n🌐 Open: http://localhost:{PORT}")
    print(f"📡 Signals: http://localhost:{PORT}/signals")
    print(f"🧪 Test TG: http://localhost:{PORT}/test-telegram\n")

    uvicorn.run(app, host="0.0.0.0", port=PORT, reload=False)
