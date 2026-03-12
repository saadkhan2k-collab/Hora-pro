# 🔮 Jagannath Hora Pro — Python Trading Bot

## Kya karta hai?

| Feature | Details |
|---|---|
| **RSI** | Overbought/Oversold detect karta hai |
| **EMA 9/21/50** | Golden cross, Death cross, trend direction |
| **MACD** | Momentum shift, bullish/bearish crossover |
| **Bollinger Bands** | Volatility breakout, %B analysis |
| **Volume spike** | Whale movement, 2x-3x avg volume |
| **Fear & Greed** | Market sentiment (0=fear, 100=greed) |
| **Hora filter** | Vedic timing — shubh/ashubh |
| **Telegram alerts** | LONG/SHORT signal change par instant alert |
| **Auto-refresh** | Har 60 second |
| **20 coins** | BTC ETH SOL BNB XRP aur 15 aur |

---

## ⚡ Setup (10 minute)

### 1. Python install karo
Python 3.9+ chahiye: https://python.org

### 2. Folder mein jao aur install karo
```bash
cd hora_pro
pip install -r requirements.txt
```

### 3. Telegram Bot banao
1. Telegram → **@BotFather** → `/newbot`
2. Naam do → token milega (e.g. `1234567890:ABCdef...`)
3. Apne bot ko message karo (ek baar)
4. **@userinfobot** → apna Chat ID lo

### 4. config.env bharo
```
TELEGRAM_TOKEN=1234567890:ABCdefGHIjklMNO
TELEGRAM_CHAT_ID=987654321
```

### 5. Server chalao
```bash
python server.py
```

### 6. Test karo
Browser mein kholo:
```
http://localhost:8000/test-telegram
```
Telegram pe message aana chahiye! ✅

---

## 📱 Telegram Alerts kaisi dikhti hain

```
🟢🚀 STRONG LONG — BTC
━━━━━━━━━━━━━━━━━━━━━━
💰 Price: $67,234.50
📉 1H: +1.2% | 24H: +3.5% | 7D: +8.2%
━━━━━━━━━━━━━━━━━━━━━━
🎯 Score: 78/100
🤝 Confluence: 83% (5L / 1S / 0W)
💪 Confidence: VERY HIGH 🔥
━━━━━━━━━━━━━━━━━━━━━━
📊 RSI: 32.5 — oversold 🟢
📈 EMA: 9>21>50 — strong uptrend 🚀
⚡ MACD: bullish crossover! ✅
🎯 BB: Price near lower band 📈
📦 Vol: High volume 2.8x avg 📈
😱 F&G: Fear (28) — slightly bullish
━━━━━━━━━━━━━━━━━━━━━━
🔮 Hora: Jupiter — SHUBH ✅
📝 Very strong LONG confluence (score 78/100)
🕐 13 Mar 2026 14:30:00
```

---

## 📡 API Endpoints

| URL | Kya milega |
|---|---|
| `http://localhost:8000/` | Server status |
| `http://localhost:8000/prices` | Live prices |
| `http://localhost:8000/signals` | Sare signals |
| `http://localhost:8000/signal/BTC` | BTC ka detail |
| `http://localhost:8000/hora` | Hora info |
| `http://localhost:8000/test-telegram` | Test alert |

---

## ⚠️ Important Notes

- **Sirf MODERATE/STRONG signals par alert** aata hai — spam nahi hoga
- **Hora change** hone par bhi alert aata hai
- Binance se OHLCV data aata hai (free, no API key)
- Agar Binance region-blocked ho → KuCoin backup automatically use hota hai
- Fear & Greed: alternative.me se (free)

---

## 🌐 24/7 Chalane ke liye (Railway.app — Free)

1. GitHub account banao → https://github.com
2. New repo banao → sari files upload karo
3. https://railway.app → GitHub se login
4. New Project → Deploy from GitHub
5. Variables mein `TELEGRAM_TOKEN` aur `TELEGRAM_CHAT_ID` daalo
6. Deploy! → URL milegi → bot mein daalo

---

## ⚠️ Disclaimer
Yeh educational tool hai. 65-72% accuracy realistic hai lekin guaranteed nahi.
Kabhi bhi poora capital ek trade mein mat lagao. Stop loss hamesha use karo.
