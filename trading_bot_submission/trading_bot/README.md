# Binance Futures Testnet — Trading Bot

A clean, production-grade Python CLI application for placing orders on the **Binance USDT-M Futures Testnet**.

---

## Features

| Feature | Details |
|---|---|
| Order types | MARKET, LIMIT, STOP (stop-limit), STOP_MARKET, TAKE_PROFIT, TAKE_PROFIT_MARKET |
| Sides | BUY and SELL |
| CLI | `argparse` with sub-commands, validation messages, clear output |
| Logging | Rotating file + console, structured format, DEBUG/INFO/ERROR levels |
| Error handling | Input validation, Binance API errors, network failures |
| Extras (bonus) | Account balance, open positions, open orders, mark price, ping |

---

## Project Structure

```
trading_bot/
├── bot/
│   ├── __init__.py          # Package exports
│   ├── client.py            # Binance REST API client (HMAC-signed)
│   ├── orders.py            # Order placement logic + OrderResult dataclass
│   ├── validators.py        # Input validation (symbol, side, qty, price …)
│   └── logging_config.py    # Rotating file + console logger setup
├── cli.py                   # CLI entry point (argparse sub-commands)
├── logs/
│   └── trading_bot.log      # Auto-created on first run
├── requirements.txt
└── README.md
```

---

## Setup

### 1. Get Testnet Credentials

1. Go to [https://testnet.binancefuture.com](https://testnet.binancefuture.com)
2. Log in / register with GitHub
3. Navigate to **API Key** → **Generate** 
4. Copy the key and secret somewhere safe

### 2. Install Dependencies

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

**Requirements:** Python 3.9+ | `requests` | `urllib3`

### 3. Set Credentials

**Recommended — environment variables:**
```bash
export BINANCE_API_KEY="your_testnet_api_key"
export BINANCE_API_SECRET="your_testnet_api_secret"
```

**Alternative — pass as flags:**
```bash
python cli.py --api-key YOUR_KEY --api-secret YOUR_SECRET order ...
```

---

## Usage

### Test Connectivity
```bash
python cli.py ping
```

### Place a Market Order (BUY)
```bash
python cli.py order --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01
```

### Place a Market Order (SELL)
```bash
python cli.py order --symbol ETHUSDT --side SELL --type MARKET --quantity 0.1
```

### Place a Limit Order
```bash
python cli.py order \
  --symbol BTCUSDT \
  --side BUY \
  --type LIMIT \
  --quantity 0.01 \
  --price 55000
```

### Place a Limit Order with IOC time-in-force
```bash
python cli.py order --symbol BTCUSDT --side SELL --type LIMIT \
  --quantity 0.01 --price 65000 --tif IOC
```

### Place a Stop-Limit Order (Bonus)
```bash
python cli.py order \
  --symbol BTCUSDT \
  --side BUY \
  --type STOP \
  --quantity 0.01 \
  --price 58500 \
  --stop-price 58000
```

### Place a Stop-Market Order (Bonus)
```bash
python cli.py order \
  --symbol BTCUSDT \
  --side SELL \
  --type STOP_MARKET \
  --quantity 0.01 \
  --stop-price 54000
```

### Check Account Balance
```bash
python cli.py balance
```

### Check Open Positions
```bash
python cli.py positions
python cli.py positions --symbol BTCUSDT
```

### Check Open Orders
```bash
python cli.py open-orders
python cli.py open-orders --symbol BTCUSDT
```

### Get Current Mark Price
```bash
python cli.py price --symbol BTCUSDT
```

### Debug Logging
```bash
python cli.py --log-level DEBUG order --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01
```

---

## Output Example

```
╔══════════════════════════════════════════════════════╗
║      Binance Futures Testnet — Trading Bot CLI       ║
╚══════════════════════════════════════════════════════╝

  Order Request
────────────────────────────────────────────────────────
  Symbol     : BTCUSDT
  Side       : BUY
  Type       : MARKET
  Quantity   : 0.01
────────────────────────────────────────────────────────

  Order Response
  ✔  Order ACCEPTED
     Order ID      : 4731829201
     Symbol        : BTCUSDT
     Side          : BUY
     Type          : MARKET
     Status        : FILLED
     Quantity      : 0.01
     Executed Qty  : 0.01
     Avg Price     : 57842.30000
```

---

## Logging

Logs are written to `logs/trading_bot.log` (rotating, up to 5 MB × 3 backups).

Log format:
```
2025-07-10 09:12:03 | INFO     | trading_bot.orders | Order placed — orderId=4731829201 status=FILLED
```

Levels:
- **DEBUG** — full request params (minus signature) + raw responses
- **INFO** — order placed / request summary
- **ERROR** — API errors, validation failures, network issues

---

## Error Handling

| Scenario | Behaviour |
|---|---|
| Missing price for LIMIT order | Clear `ValueError` printed; exit code 1 |
| Invalid symbol | Caught, `BinanceAPIError` printed |
| Network timeout / 5xx | Auto-retried 3×, then error printed |
| Invalid side/type | Validated before any API call |
| Missing credentials | Detected early; friendly message printed |

---

## Assumptions

- All orders target the **USDT-M Futures Testnet** (`https://testnet.binancefuture.com`)
- Default position mode is **One-Way** (hedge mode not supported by this CLI)
- Quantity precision must match Binance's exchange filters (see `get_exchange_info`)
- No live mainnet support — testnet credentials only

---

## Dependencies

```
requests>=2.31.0
urllib3>=2.0.0
```

No third-party Binance SDK used — all API calls are raw HMAC-signed REST requests for full transparency and control.
