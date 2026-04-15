#!/usr/bin/env python3
"""CLI entry point for the Binance Futures Testnet trading bot.

Supports both single-command (argparse) and interactive modes.
"""

from __future__ import annotations

import argparse
import logging
import sys

from dotenv import load_dotenv
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Confirm, Prompt
from rich.table import Table

from bot.client import BinanceAPIError, BinanceClient
from bot.config import Settings, load_settings
from bot.logging_config import setup_logging
from bot.orders import format_order_response, format_order_summary, place_order
from bot.validators import ValidationError, build_order_params

load_dotenv()
console = Console()


# ── Argparse ─────────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="trading-bot",
        description="Binance Futures Testnet trading bot (USDT-M)",
    )
    p.add_argument(
        "--dry-run", action="store_true",
        help="Validate inputs and show the request but do NOT send the order",
    )
    sub = p.add_subparsers(dest="command")

    # -- order
    op = sub.add_parser("order", help="Place a single order")
    op.add_argument("--symbol", required=True, help="Trading pair (e.g. BTCUSDT)")
    op.add_argument("--side", required=True, choices=["BUY", "SELL"])
    op.add_argument("--type", dest="order_type", required=True,
                    choices=["MARKET", "LIMIT", "STOP_LIMIT"])
    op.add_argument("--quantity", required=True, help="Order quantity")
    op.add_argument("--price", default=None, help="Limit price (required for LIMIT/STOP_LIMIT)")
    op.add_argument("--stop-price", default=None, help="Stop price (required for STOP_LIMIT)")

    # -- account
    sub.add_parser("account", help="Show account balances")

    # -- positions
    sub.add_parser("positions", help="Show open positions")

    # -- open-orders
    oo = sub.add_parser("open-orders", help="List open orders")
    oo.add_argument("--symbol", default=None, help="Filter by symbol (optional)")

    # -- history
    ho = sub.add_parser("history", help="Show recent order history for a symbol")
    ho.add_argument("--symbol", required=True, help="Trading pair")
    ho.add_argument("--limit", type=int, default=10, help="Number of orders (default 10)")

    # -- cancel
    co = sub.add_parser("cancel", help="Cancel an open order")
    co.add_argument("--symbol", required=True, help="Trading pair")
    co.add_argument("--order-id", required=True, type=int, help="Order ID to cancel")

    # -- cancel-all
    ca = sub.add_parser("cancel-all", help="Cancel ALL open orders for a symbol")
    ca.add_argument("--symbol", required=True, help="Trading pair")

    # -- interactive
    sub.add_parser("interactive", help="Launch interactive menu")

    return p


# ── Display helpers ──────────────────────────────────────────────────

def show_account(client: BinanceClient) -> None:
    info = client.account_info()
    table = Table(title="Account Balances (non-zero)", show_lines=True)
    table.add_column("Asset", style="bold")
    table.add_column("Wallet Balance", justify="right")
    table.add_column("Unrealised PnL", justify="right")
    table.add_column("Margin Balance", justify="right")

    for asset in info.get("assets", []):
        bal = float(asset.get("walletBalance", 0))
        if bal != 0:
            table.add_row(
                asset["asset"],
                f"{bal:,.4f}",
                asset.get("unrealizedProfit", "0"),
                asset.get("marginBalance", "0"),
            )
    console.print(table)


def show_positions(client: BinanceClient) -> None:
    positions = client.get_positions()
    active = [p for p in positions if float(p.get("positionAmt", 0)) != 0]

    if not active:
        console.print("[dim]No open positions.[/dim]")
        return

    table = Table(title="Open Positions", show_lines=True)
    table.add_column("Symbol", style="bold")
    table.add_column("Side", justify="center")
    table.add_column("Size", justify="right")
    table.add_column("Entry Price", justify="right")
    table.add_column("Mark Price", justify="right")
    table.add_column("PnL", justify="right")
    table.add_column("Leverage", justify="center")

    for p in active:
        amt = float(p.get("positionAmt", 0))
        side = "LONG" if amt > 0 else "SHORT"
        pnl = p.get("unRealizedProfit", "0")
        table.add_row(
            p["symbol"],
            side,
            str(abs(amt)),
            p.get("entryPrice", "N/A"),
            p.get("markPrice", "N/A"),
            pnl,
            p.get("leverage", "N/A"),
        )
    console.print(table)


def show_open_orders(client: BinanceClient, symbol: str | None = None) -> None:
    orders = client.get_open_orders(symbol)

    if not orders:
        console.print("[dim]No open orders.[/dim]")
        return

    table = Table(title="Open Orders", show_lines=True)
    table.add_column("Order ID", style="bold")
    table.add_column("Symbol")
    table.add_column("Type")
    table.add_column("Side")
    table.add_column("Qty", justify="right")
    table.add_column("Price", justify="right")
    table.add_column("Stop Price", justify="right")
    table.add_column("Status")

    for o in orders:
        table.add_row(
            str(o["orderId"]),
            o["symbol"],
            o["type"],
            o["side"],
            o["origQty"],
            o.get("price", "N/A"),
            o.get("stopPrice", "N/A"),
            o["status"],
        )
    console.print(table)


def show_order_history(client: BinanceClient, symbol: str, limit: int = 10) -> None:
    orders = client.get_all_orders(symbol, limit=limit)

    if not orders:
        console.print("[dim]No orders found.[/dim]")
        return

    table = Table(title=f"Order History - {symbol} (last {limit})", show_lines=True)
    table.add_column("Order ID", style="bold")
    table.add_column("Type")
    table.add_column("Side")
    table.add_column("Qty", justify="right")
    table.add_column("Executed", justify="right")
    table.add_column("Avg Price", justify="right")
    table.add_column("Status")

    for o in orders:
        table.add_row(
            str(o["orderId"]),
            o["type"],
            o["side"],
            o["origQty"],
            o["executedQty"],
            o.get("avgPrice", "N/A"),
            o["status"],
        )
    console.print(table)


# ── Order execution ──────────────────────────────────────────────────

def execute_order(
    client: BinanceClient,
    symbol: str,
    side: str,
    order_type: str,
    quantity: str,
    price: str | None,
    stop_price: str | None,
    dry_run: bool = False,
) -> None:
    logger = logging.getLogger("trading_bot")

    try:
        params = build_order_params(symbol, side, order_type, quantity, price, stop_price)
    except ValidationError as exc:
        console.print(f"[red bold]Validation error:[/red bold] {exc}")
        logger.warning("Validation failed: %s", exc)
        return

    print(format_order_summary(params), flush=True)

    if dry_run:
        console.print("[yellow bold]-- DRY RUN -- order was NOT sent.[/yellow bold]")
        logger.info("Dry-run: order not submitted")
        return

    try:
        resp = place_order(client, params)
    except BinanceAPIError as exc:
        console.print(f"[red bold]API error:[/red bold] {exc}")
        logger.error("Binance API error: %s", exc)
        return
    except Exception as exc:
        console.print(f"[red bold]Unexpected error:[/red bold] {exc}")
        logger.exception("Unexpected error during order placement")
        return

    print(format_order_response(resp), flush=True)
    console.print("[green bold]Order placed successfully.[/green bold]")


# ── Interactive mode ─────────────────────────────────────────────────


def interactive_order(client: BinanceClient, settings: Settings) -> None:
    console.print(Panel("[bold]Place a New Order[/bold]", style="cyan"))

    symbol = Prompt.ask("[bold]Symbol[/bold]", default=settings.default_symbol)
    side = Prompt.ask("[bold]Side[/bold]", choices=["BUY", "SELL"])
    order_type = Prompt.ask("[bold]Order type[/bold]", choices=["MARKET", "LIMIT", "STOP_LIMIT"])
    quantity = Prompt.ask("[bold]Quantity[/bold]")

    price = None
    stop_price = None
    if order_type in ("LIMIT", "STOP_LIMIT"):
        price = Prompt.ask("[bold]Price[/bold]")
    if order_type == "STOP_LIMIT":
        stop_price = Prompt.ask("[bold]Stop price[/bold]")

    execute_order(client, symbol, side, order_type, quantity, price, stop_price)


def interactive_cancel(client: BinanceClient, settings: Settings) -> None:
    symbol = Prompt.ask("[bold]Symbol[/bold]", default=settings.default_symbol)
    show_open_orders(client, symbol)
    order_id = Prompt.ask("[bold]Order ID to cancel[/bold]")
    try:
        resp = client.cancel_order(symbol, int(order_id))
        console.print(f"[green bold]Cancelled order {resp.get('orderId')}.[/green bold]")
    except BinanceAPIError as exc:
        console.print(f"[red bold]Cancel failed:[/red bold] {exc}")


def interactive_loop(client: BinanceClient, settings: Settings) -> None:
    console.print(
        Panel(
            "[bold]Binance Futures Testnet - Trading Bot[/bold]\n"
            "Place orders, manage positions, and more.",
            style="bright_blue",
            subtitle="USDT-M Futures",
        )
    )

    menu = {
        "order": "Place a new order",
        "account": "View account balances",
        "positions": "View open positions",
        "open-orders": "View open orders",
        "history": "View order history",
        "cancel": "Cancel an order",
        "quit": "Exit",
    }

    while True:
        console.print()
        for key, desc in menu.items():
            console.print(f"  [bold]{key:14s}[/bold] {desc}")
        console.print()

        choice = Prompt.ask(
            "[bold]Choose an action[/bold]",
            choices=list(menu.keys()),
            default="order",
        )

        if choice == "quit":
            console.print("[dim]Goodbye.[/dim]")
            break
        elif choice == "order":
            interactive_order(client, settings)
        elif choice == "account":
            show_account(client)
        elif choice == "positions":
            show_positions(client)
        elif choice == "open-orders":
            sym = Prompt.ask("[bold]Symbol (blank for all)[/bold]", default="")
            show_open_orders(client, sym or None)
        elif choice == "history":
            sym = Prompt.ask("[bold]Symbol[/bold]", default=settings.default_symbol)
            show_order_history(client, sym)
        elif choice == "cancel":
            interactive_cancel(client, settings)


# ── Main ─────────────────────────────────────────────────────────────

def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    settings = load_settings()
    logger = setup_logging(settings)

    if not settings.credentials_present:
        console.print(
            "[red bold]Missing API credentials.[/red bold]\n"
            "Set BINANCE_API_KEY and BINANCE_API_SECRET in a .env file or as env vars.\n"
            "See .env.example for all configuration options."
        )
        sys.exit(1)

    dry_run = getattr(args, "dry_run", False)

    with BinanceClient(settings) as client:
        cmd = args.command

        if cmd == "order":
            execute_order(
                client,
                args.symbol, args.side, args.order_type,
                args.quantity, args.price,
                getattr(args, "stop_price", None),
                dry_run=dry_run,
            )
        elif cmd == "account":
            show_account(client)
        elif cmd == "positions":
            show_positions(client)
        elif cmd == "open-orders":
            show_open_orders(client, args.symbol)
        elif cmd == "history":
            show_order_history(client, args.symbol, args.limit)
        elif cmd == "cancel":
            try:
                resp = client.cancel_order(args.symbol, args.order_id)
                console.print(f"[green bold]Cancelled order {resp.get('orderId')}.[/green bold]")
            except BinanceAPIError as exc:
                console.print(f"[red bold]Cancel failed:[/red bold] {exc}")
                logger.error("Cancel failed: %s", exc)
        elif cmd == "cancel-all":
            if Confirm.ask(f"Cancel ALL open orders for [bold]{args.symbol}[/bold]?"):
                try:
                    client.cancel_all_orders(args.symbol)
                    console.print("[green bold]All open orders cancelled.[/green bold]")
                except BinanceAPIError as exc:
                    console.print(f"[red bold]Cancel failed:[/red bold] {exc}")
                    logger.error("Cancel-all failed: %s", exc)
        elif cmd == "interactive":
            interactive_loop(client, settings)
        else:
            interactive_loop(client, settings)


if __name__ == "__main__":
    main()
