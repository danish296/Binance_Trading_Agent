# Trading Bot - Binance Futures Testnet (USDT-M)

A production-quality Python CLI application for placing and managing orders on **Binance Futures Testnet**. Features a clean layered architecture, automatic server-time synchronisation, retry logic with exponential backoff, comprehensive input validation, structured logging, and a full test suite.

---

## Highlights

| Area | What's Implemented |
|---|---|
| **Order types** | Market, Limit, **Stop-Market** (bonus) |
| **Sides** | BUY / SELL |
| **CLI modes** | Single-command via `argparse` **+** interactive Rich menu (bonus) |
| **Extra commands** | `positions`, `open-orders`, `history`, `cancel`, `cancel-all`, `account` |
| **Dry-run mode** | `--dry-run` validates everything but does **not** send the order |
| **Validation** | Symbol format, side, type, quantity, price - clear error messages |
| **Logging** | Per-run timestamped log files with full request/response details |
| **Error handling** | API errors, network timeouts, transient 5xx retries, invalid input |
| **Configuration** | All settings driven by `.env` / environment variables |
| **Time sync** | Auto-calculates server clock offset to prevent `recvWindow` errors |
| **Retry policy** | Configurable exponential backoff on transient failures |
| **Tests** | 40 unit tests covering validators, order building, config, and formatting |

---

## Project Structure

```
trading-bot/
├── bot/
│   ├── __init__.py
│   ├── config.py            # Centralised env-driven settings
│   ├── client.py            # Binance REST client (HMAC signing, retry, time sync)
│   ├── orders.py            # Order building, placement, formatting
│   ├── validators.py        # Typed input validation with clear errors
│   └── logging_config.py    # File + console logging setup
├── tests/
│   ├── test_config.py       # Settings / env override tests
│   ├── test_orders.py       # Order param building + formatting tests
│   └── test_validators.py   # Input validation tests (symbol, side, type, qty, price)
├── logs/                    # Auto-generated timestamped log files
├── cli.py                   # CLI entry point (argparse + interactive)
├── .env.example             # Full configuration template
├── .gitignore
├── requirements.txt
└── README.md
```

**Architecture:** The codebase follows a layered design:

```
CLI Layer (cli.py)
    ↓ calls
Order Logic (orders.py + validators.py)
    ↓ calls
API Client (client.py)
    ↓ uses
Configuration (config.py) + Logging (logging_config.py)
```

Each layer has a single responsibility and can be tested or swapped independently.

---

## Setup

### 1. Clone the Repository

The default branch is **`main`**.

```bash
git clone https://github.com/danish296/Binance_Trading_Agent.git
cd Binance_Trading_Agent
```

If your fork or mirror still uses `master` as the remote default, clone explicitly with:

```bash
git clone -b main https://github.com/danish296/Binance_Trading_Agent.git
```

**Repository owners (GitHub):** To make **`main`** the default branch on GitHub: open the repo → **Settings** → **General** → **Default branch** → switch to **`main`** → **Update**. After that, you can remove the old **`master`** branch under **Branches** if it is no longer needed.

### 2. Create a Virtual Environment

```bash
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS / Linux
source .venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Credentials

```bash
cp .env.example .env
```

Open `.env` and paste your **Binance Futures Testnet** API key and secret. Get them at [testnet.binancefuture.com](https://testnet.binancefuture.com).

The `.env.example` file documents every configurable setting (timeout, retries, log level, etc.).

### 5. Verify Everything Works

```bash
# Run the test suite (no API key needed)
python -m pytest tests/ -v

# Quick connectivity check
python cli.py account
```

---

## Usage

### Placing Orders (single-command mode)

**Market order:**
```bash
python cli.py order --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001
```

**Limit order:**
```bash
python cli.py order --symbol ETHUSDT --side SELL --type LIMIT --quantity 0.01 --price 3500
```

**Stop-Market order (bonus third type):**
```bash
python cli.py order --symbol BTCUSDT --side SELL --type STOP_LIMIT --quantity 0.001 --price 80000 --stop-price 79500
```

**Dry-run (validate without sending):**
```bash
python cli.py --dry-run order --symbol BTCUSDT --side BUY --type MARKET --quantity 0.5
```

### Account & Position Management

```bash
# View account balances
python cli.py account

# View open positions with PnL
python cli.py positions

# List open orders (optionally filter by symbol)
python cli.py open-orders --symbol BTCUSDT

# View order history
python cli.py history --symbol BTCUSDT --limit 10

# Cancel a specific order
python cli.py cancel --symbol ETHUSDT --order-id 8645458831

# Cancel ALL open orders for a symbol
python cli.py cancel-all --symbol ETHUSDT
```

### Interactive Mode (bonus enhanced UX)

```bash
python cli.py interactive
# or simply:
python cli.py
```

Presents a menu-driven interface with Rich-formatted prompts for placing orders, viewing positions, checking balances, browsing order history, and cancelling orders.

---

## Example Output

### Market Order (FILLED)

```
+--- Order Request ---------------------
|  Symbol      : BTCUSDT
|  Side        : BUY
|  Type        : MARKET
|  Quantity    : 0.001
+---------------------------------------
+--- Order Response --------------------
|  Order ID    : 13037451295
|  Status      : FILLED
|  Symbol      : BTCUSDT
|  Side        : BUY
|  Type        : MARKET
|  Orig Qty    : 0.0010
|  Executed    : 0.0010
|  Avg Price   : 74074.300000
|  Time        : 1776274076804
+---------------------------------------
Order placed successfully.
```

### Dry-Run Mode

```
+--- Order Request ---------------------
|  Symbol      : BTCUSDT
|  Side        : BUY
|  Type        : MARKET
|  Quantity    : 0.5
+---------------------------------------
-- DRY RUN -- order was NOT sent.
```

---

## Log Files

Every run generates a timestamped log in `logs/` (e.g. `trade_20260415_225744.log`). Log content includes:

- Server time synchronisation offset
- Full API request parameters (method, path, signed params)
- Raw JSON API responses
- Retry attempts on transient failures
- Validation warnings and error tracebacks

**Sample log entry:**
```
2026-04-15 22:57:44 | INFO     | trading_bot | Time sync: server offset = +11859 ms
2026-04-15 22:57:44 | INFO     | trading_bot | Placing BUY MARKET order: BTCUSDT qty=0.001000
2026-04-15 22:57:44 | DEBUG    | trading_bot | -> POST /fapi/v1/order params={...}
2026-04-15 22:57:44 | DEBUG    | trading_bot | <- 200 {"orderId":13037451295,"status":"FILLED",...}
2026-04-15 22:57:44 | INFO     | trading_bot | Order placed -> id=13037451295 status=FILLED execQty=0.0010 avgPrice=74074.300000
```

**Included deliverable logs:**
- `logs/trade_20260415_225744.log` - Market BUY order (BTCUSDT, FILLED)
- `logs/trade_20260415_225752.log` - Limit SELL order (ETHUSDT, NEW)

---

## Running Tests

```bash
python -m pytest tests/ -v
```

```
tests/test_config.py      5 passed   - Settings defaults, env overrides, credential checks
tests/test_orders.py      6 passed   - API param building, summary/response formatting
tests/test_validators.py 29 passed   - Symbol, side, type, quantity, price validation
                         40 passed total
```

Tests run without any API keys or network access.

---

## Configuration Reference

All settings can be overridden via `.env` or environment variables:

| Variable | Default | Description |
|---|---|---|
| `BINANCE_API_KEY` | *(required)* | Testnet API key |
| `BINANCE_API_SECRET` | *(required)* | Testnet API secret |
| `BINANCE_BASE_URL` | `https://testnet.binancefuture.com` | API base URL |
| `REQUEST_TIMEOUT` | `15.0` | HTTP timeout in seconds |
| `RECV_WINDOW` | `5000` | Timestamp tolerance (ms) |
| `MAX_RETRIES` | `3` | Retry count for transient failures |
| `RETRY_BACKOFF_SECS` | `0.5` | Initial backoff (doubles each retry) |
| `LOG_DIR` | `logs` | Log output directory |
| `LOG_LEVEL` | `DEBUG` | Minimum log level (DEBUG/INFO/WARNING/ERROR) |
| `DEFAULT_SYMBOL` | `BTCUSDT` | Default symbol in interactive mode |

---

## Assumptions

- **Testnet only** - the base URL defaults to `https://testnet.binancefuture.com`. No live trading unless `BINANCE_BASE_URL` is explicitly changed.
- **USDT-M pairs** - symbols are validated to end in `USDT`.
- **No strategy logic** - this bot places and manages individual orders; it does not implement automated trading strategies.
- **Quantity precision** - quantities are sent as-is. A production system would query `exchangeInfo` for `stepSize` / `tickSize` filters.
- **Stop-Market** is implemented as the bonus third order type using Binance's `STOP_MARKET` API type.
- **Time sync** is performed once at client initialisation. For long-running sessions, the offset is stable enough for the testnet's `recvWindow`.

---

## Tech Stack

| Dependency | Purpose |
|---|---|
| **httpx** | Modern HTTP client with timeout and connection pooling |
| **python-dotenv** | Loads `.env` configuration |
| **rich** | Terminal formatting for interactive mode and tables |
| **pytest** | Test framework |
