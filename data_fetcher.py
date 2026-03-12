"""
╔══════════════════════════════════════════════════════╗
║   DATA FETCHER                                       ║
║   Binance OHLCV + CoinGecko prices + Fear & Greed   ║
╚══════════════════════════════════════════════════════╝
"""

import asyncio
from typing import Dict, List, Optional, Tuple
import httpx

# ── Coin list ──────────────────────────────────────────
COINS = [
    "BTC", "ETH", "BNB", "XRP", "SOL", "DOGE", "ADA", "AVAX",
    "LINK", "DOT", "NEAR", "PEPE", "SUI", "WIF", "ARB",
    "OP", "INJ", "TRX", "SHIB", "TON",
]

COINGECKO_IDS = {
    "BTC":  "bitcoin",        "ETH":  "ethereum",
    "BNB":  "binancecoin",    "XRP":  "ripple",
    "SOL":  "solana",         "DOGE": "dogecoin",
    "ADA":  "cardano",        "AVAX": "avalanche-2",
    "LINK": "chainlink",      "DOT":  "polkadot",
    "NEAR": "near",           "PEPE": "pepe",
    "SUI":  "sui",            "WIF":  "dogwifcoin",
    "ARB":  "arbitrum",       "OP":   "optimism",
    "INJ":  "injective-protocol", "TRX": "tron",
    "SHIB": "shiba-inu",      "TON":  "the-open-network",
}

BINANCE_PAIRS = {sym: f"{sym}USDT" for sym in COINS}
# Exceptions
BINANCE_PAIRS["BNB"]  = "BNBUSDT"
BINANCE_PAIRS["SHIB"] = "SHIBUSDT"
BINANCE_PAIRS["PEPE"] = "PEPEUSDT"


# ══════════════════════════════════════════════
#  BINANCE OHLCV (free, no API key needed)
# ══════════════════════════════════════════════

async def fetch_ohlcv(
    symbol: str,
    interval: str = "1h",
    limit: int = 100,
) -> Optional[Dict]:
    """
    Binance public API se OHLCV data.
    interval: 1m, 5m, 15m, 1h, 4h, 1d
    Returns: dict with opens, highs, lows, closes, volumes
    """
    pair = BINANCE_PAIRS.get(symbol, f"{symbol}USDT")
    url  = "https://api.binance.com/api/v3/klines"
    params = {"symbol": pair, "interval": interval, "limit": limit}

    try:
        async with httpx.AsyncClient(timeout=15) as client:
            res = await client.get(url, params=params)
            if res.status_code == 451:
                # Binance region-blocked — try backup
                return await fetch_ohlcv_backup(symbol, interval, limit)
            res.raise_for_status()
            data = res.json()

        # Binance kline format:
        # [open_time, open, high, low, close, volume, ...]
        opens   = [float(k[1]) for k in data]
        highs   = [float(k[2]) for k in data]
        lows    = [float(k[3]) for k in data]
        closes  = [float(k[4]) for k in data]
        volumes = [float(k[5]) for k in data]

        return {
            "opens":   opens,
            "highs":   highs,
            "lows":    lows,
            "closes":  closes,
            "volumes": volumes,
            "source":  "Binance",
        }
    except Exception as e:
        print(f"  Binance OHLCV error for {symbol}: {e}")
        return await fetch_ohlcv_backup(symbol, interval, limit)


async def fetch_ohlcv_backup(
    symbol: str,
    interval: str = "1h",
    limit: int = 100,
) -> Optional[Dict]:
    """KuCoin as backup for Binance-blocked regions."""
    # Map interval
    interval_map = {"1m":"1min","5m":"5min","15m":"15min",
                    "1h":"1hour","4h":"4hour","1d":"1day"}
    kc_interval = interval_map.get(interval, "1hour")
    pair = f"{symbol}-USDT"
    url  = f"https://api.kucoin.com/api/v1/market/candles"
    params = {"symbol": pair, "type": kc_interval}

    try:
        async with httpx.AsyncClient(timeout=15) as client:
            res = await client.get(url, params=params)
            res.raise_for_status()
            data = res.json().get("data", [])[:limit]

        # KuCoin: [time, open, close, high, low, volume, turnover]
        # Note: reversed order (newest first)
        data = list(reversed(data))
        opens   = [float(k[1]) for k in data]
        closes  = [float(k[2]) for k in data]
        highs   = [float(k[3]) for k in data]
        lows    = [float(k[4]) for k in data]
        volumes = [float(k[5]) for k in data]

        return {
            "opens":   opens,
            "highs":   highs,
            "lows":    lows,
            "closes":  closes,
            "volumes": volumes,
            "source":  "KuCoin",
        }
    except Exception as e:
        print(f"  KuCoin backup error for {symbol}: {e}")
        return None


# ══════════════════════════════════════════════
#  COINGECKO — Current prices + 24h change
# ══════════════════════════════════════════════

async def fetch_current_prices() -> Dict:
    """CoinGecko se current prices."""
    ids = ",".join(COINGECKO_IDS.values())
    url = (
        "https://api.coingecko.com/api/v3/coins/markets"
        f"?vs_currency=usd&ids={ids}"
        "&price_change_percentage=1h,24h,7d"
        "&order=market_cap_desc&per_page=50&page=1"
    )
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            res = await client.get(url, headers={"Accept": "application/json"})
            res.raise_for_status()
            data = res.json()

        id_to_sym = {v: k for k, v in COINGECKO_IDS.items()}
        result = {}
        for coin in data:
            sym = id_to_sym.get(coin["id"])
            if sym:
                result[sym] = {
                    "price":  coin.get("current_price") or 0,
                    "h1":     coin.get("price_change_percentage_1h_in_currency")  or 0,
                    "h24":    coin.get("price_change_percentage_24h_in_currency") or 0,
                    "d7":     coin.get("price_change_percentage_7d_in_currency")  or 0,
                    "volume": coin.get("total_volume") or 0,
                    "mcap":   coin.get("market_cap")   or 0,
                }
        return result
    except Exception as e:
        print(f"CoinGecko error: {e}")
        return {}


# ══════════════════════════════════════════════
#  FEAR & GREED INDEX
# ══════════════════════════════════════════════

async def fetch_fear_greed() -> Optional[int]:
    """alternative.me se Fear & Greed Index (0=fear, 100=greed)."""
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            res = await client.get("https://api.alternative.me/fng/?limit=1")
            res.raise_for_status()
            data = res.json()
            return int(data["data"][0]["value"])
    except Exception as e:
        print(f"Fear & Greed error: {e}")
        return None


# ══════════════════════════════════════════════
#  BATCH OHLCV fetch with rate limit
# ══════════════════════════════════════════════

async def fetch_all_ohlcv(
    symbols: List[str] = COINS,
    interval: str = "1h",
    limit: int = 100,
    delay: float = 0.15,  # seconds between requests (rate limit)
) -> Dict[str, Optional[Dict]]:
    """Sare coins ka OHLCV parallel fetch karta hai."""
    results = {}
    semaphore = asyncio.Semaphore(5)  # max 5 concurrent requests

    async def fetch_one(sym):
        async with semaphore:
            await asyncio.sleep(delay)
            results[sym] = await fetch_ohlcv(sym, interval, limit)

    await asyncio.gather(*[fetch_one(sym) for sym in symbols])
    return results
