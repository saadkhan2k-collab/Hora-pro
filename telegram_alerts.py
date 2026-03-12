"""
╔══════════════════════════════════════════════════════╗
║   TELEGRAM ALERTS                                    ║
╚══════════════════════════════════════════════════════╝
"""

import os
import asyncio
from datetime import datetime
from typing import Dict, Optional
import httpx

TELEGRAM_TOKEN   = os.getenv("TELEGRAM_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")


def fmt_price(p: float) -> str:
    if p >= 1000:  return f"${p:,.2f}"
    if p >= 1:     return f"${p:.4f}"
    if p >= 0.001: return f"${p:.6f}"
    return f"${p:.8f}"


async def send_message(text: str):
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        print(f"[Telegram] {text[:120]}")
        return
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            await client.post(url, json={
                "chat_id":    TELEGRAM_CHAT_ID,
                "text":       text,
                "parse_mode": "HTML",
            })
    except Exception as e:
        print(f"Telegram send error: {e}")


def build_signal_alert(sym: str, sig: Dict, price_data: Dict) -> str:
    act        = sig["act"]
    strength   = sig["strength"]
    score      = sig["score"]
    conf       = sig["confidence"]
    confluence = sig["confluence"]
    hora       = sig["hora"]
    inds       = sig.get("indicators", {})

    icon  = "🟢🚀" if act == "LONG" else "🔴📉"
    bar   = "━" * 22

    price = price_data.get("price", 0)
    h1    = price_data.get("h1", 0)
    h24   = price_data.get("h24", 0)
    d7    = price_data.get("d7", 0)

    # Indicator summary
    rsi_line  = ""
    ema_line  = ""
    macd_line = ""
    bb_line   = ""
    vol_line  = ""
    fg_line   = ""

    if "rsi" in inds:
        rsi_val = inds["rsi"].get("value", 0)
        rsi_line = f"📊 RSI: <b>{rsi_val:.1f}</b> — {inds['rsi'].get('reason','')}\n"
    if "ema" in inds:
        ema_line = f"📈 EMA: {inds['ema'].get('reason','')}\n"
    if "macd" in inds:
        macd_line = f"⚡ MACD: {inds['macd'].get('reason','')}\n"
    if "bollinger" in inds:
        bb_line = f"🎯 BB: {inds['bollinger'].get('reason','')}\n"
    if "volume" in inds:
        ratio = inds['volume'].get('ratio', 1)
        vol_line = f"📦 Vol: {inds['volume'].get('reason','')} ({ratio:.1f}x)\n"
    if "fearGreed" in inds and inds["fearGreed"].get("value") is not None:
        fg_line = f"😱 F&G: {inds['fearGreed'].get('label','')}\n"

    votes = f"{sig.get('longVotes',0)}L / {sig.get('shortVotes',0)}S / {sig.get('waitVotes',0)}W"

    text = (
        f"{icon} <b>{strength} {act} — {sym}</b>\n"
        f"{bar}\n"
        f"💰 Price: <b>{fmt_price(price)}</b>\n"
        f"📉 1H: {h1:+.2f}% | 24H: {h24:+.2f}% | 7D: {d7:+.2f}%\n"
        f"{bar}\n"
        f"🎯 Score: <b>{score}/100</b>\n"
        f"🤝 Confluence: <b>{confluence:.0f}%</b> ({votes})\n"
        f"💪 Confidence: <b>{conf}</b>\n"
        f"{bar}\n"
        f"{rsi_line}"
        f"{ema_line}"
        f"{macd_line}"
        f"{bb_line}"
        f"{vol_line}"
        f"{fg_line}"
        f"{bar}\n"
        f"🔮 Hora: <b>{hora['planet']}</b> — {hora['label']}\n"
        f"📝 {sig['reason']}\n"
        f"🕐 {datetime.now().strftime('%d %b %Y %H:%M:%S')}"
    )
    return text


async def send_signal_alert(sym: str, sig: Dict, price_data: Dict):
    text = build_signal_alert(sym, sig, price_data)
    await send_message(text)


async def send_startup_message(coin_count: int):
    hora_info = __import__("hora_engine").get_hora()
    text = (
        f"✅ <b>Jagannath Hora Pro Bot — Started!</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"📊 Coins monitoring: <b>{coin_count}</b>\n"
        f"🔮 Current Hora: <b>{hora_info['planet']}</b> — {hora_info['label']}\n"
        f"📡 Indicators: RSI · EMA · MACD · BB · Volume · F&G\n"
        f"⏱ Refresh: har 60 second\n"
        f"🕐 {datetime.now().strftime('%d %b %Y %H:%M:%S')}\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"Ab LONG/SHORT signals aane lagenge! 🚀"
    )
    await send_message(text)


async def send_hora_change_alert(new_hora: Dict):
    """Jab hora change ho toh alert."""
    if new_hora["trade"]:
        text = (
            f"🔔 <b>SHUBH HORA SHURU — {new_hora['planet']} {new_hora['symbol']}</b>\n"
            f"✅ {new_hora['desc']}\n"
            f"⏱ {new_hora['minutesLeft']} minutes chalega\n"
            f"🕐 {datetime.now().strftime('%H:%M:%S')}"
        )
    else:
        text = (
            f"⚠️ <b>ASHUBH HORA — {new_hora['planet']} {new_hora['symbol']}</b>\n"
            f"🚫 {new_hora['desc']} — trading avoid karo\n"
            f"🕐 {datetime.now().strftime('%H:%M:%S')}"
        )
    await send_message(text)


async def send_test_alert():
    hora = __import__("hora_engine").get_hora()
    text = (
        f"🧪 <b>Test Alert — Jagannath Hora Pro</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"✅ Telegram connected!\n"
        f"🔮 Hora: <b>{hora['planet']}</b> — {hora['label']}\n"
        f"📊 Indicators: RSI · EMA · MACD · BB · Volume\n"
        f"🕐 {datetime.now().strftime('%d %b %Y %H:%M:%S')}"
    )
    await send_message(text)
