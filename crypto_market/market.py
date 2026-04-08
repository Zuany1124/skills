#!/usr/bin/env python3
# /// script
# dependencies = ["requests", "tabulate"]
# ///
"""加密货币实时行情工具 - 支持行情查询、K线、涨跌排行、自选股"""

import argparse
import json
import os
import sys
from datetime import datetime

import requests
from tabulate import tabulate

BINANCE_BASE = "https://api.binance.com"
COINGECKO_BASE = "https://api.coingecko.com/api/v3"
WATCHLIST_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "watchlist.json")
TIMEOUT = 10


# ── Helpers ──────────────────────────────────────────────────────────────────

def fmt_price(price):
    p = float(price)
    if p >= 1:
        return f"${p:,.2f}"
    elif p >= 0.01:
        return f"${p:.4f}"
    else:
        return f"${p:.8f}"


def fmt_pct(pct):
    p = float(pct)
    sign = "+" if p >= 0 else ""
    return f"{sign}{p:.2f}%"


def fmt_volume(vol):
    v = float(vol)
    if v >= 1e9:
        return f"${v/1e9:.2f}B"
    elif v >= 1e6:
        return f"${v/1e6:.2f}M"
    elif v >= 1e3:
        return f"${v/1e3:.2f}K"
    return f"${v:.2f}"


def api_get(url, params=None):
    try:
        resp = requests.get(url, params=params, timeout=TIMEOUT)
        resp.raise_for_status()
        return resp.json()
    except requests.exceptions.Timeout:
        print(f"错误: 请求超时 ({url})", file=sys.stderr)
        sys.exit(1)
    except requests.exceptions.HTTPError as e:
        print(f"错误: HTTP {e.response.status_code} - {e.response.text[:200]}", file=sys.stderr)
        sys.exit(1)
    except requests.exceptions.RequestException as e:
        print(f"错误: 网络请求失败 - {e}", file=sys.stderr)
        sys.exit(1)


def md_table(headers, rows):
    """输出 Markdown 表格"""
    print(tabulate(rows, headers=headers, tablefmt="pipe"))


# ── Quote ────────────────────────────────────────────────────────────────────

def cmd_quote(symbols):
    if not symbols:
        print("请提供至少一个交易对，例如: quote BTC ETH SOL")
        return

    pairs = [s.upper() + "USDT" for s in symbols]
    data = api_get(f"{BINANCE_BASE}/api/v3/ticker/24hr")

    pair_set = set(pairs)
    results = [t for t in data if t["symbol"] in pair_set]

    if not results:
        print(f"未找到交易对: {', '.join(symbols)}")
        return

    order = {p: i for i, p in enumerate(pairs)}
    results.sort(key=lambda t: order.get(t["symbol"], 999))

    print(f"## 实时行情\n")
    rows = []
    for t in results:
        sym = t["symbol"].replace("USDT", "")
        rows.append([
            sym,
            fmt_price(t["lastPrice"]),
            fmt_pct(t["priceChangePercent"]),
            fmt_volume(t["quoteVolume"]),
            fmt_price(t["highPrice"]),
            fmt_price(t["lowPrice"]),
        ])

    md_table(["Symbol", "Price", "24h%", "Volume(USDT)", "High", "Low"], rows)


# ── Kline ────────────────────────────────────────────────────────────────────

VALID_INTERVALS = {"1m", "5m", "15m", "1h", "4h", "1d"}


def cmd_kline(symbol, interval, limit):
    if interval not in VALID_INTERVALS:
        print(f"无效间隔: {interval}，支持: {', '.join(sorted(VALID_INTERVALS))}")
        return

    pair = symbol.upper() + "USDT"
    data = api_get(f"{BINANCE_BASE}/api/v3/klines", {
        "symbol": pair,
        "interval": interval,
        "limit": limit,
    })

    if not data:
        print(f"未找到 {symbol} 的K线数据")
        return

    print(f"## {symbol.upper()}/USDT K线 ({interval}, 最近{limit}根)\n")
    rows = []
    for k in data:
        ts = datetime.fromtimestamp(k[0] / 1000).strftime("%m-%d %H:%M")
        o, h, l, c, vol = k[1], k[2], k[3], k[4], k[5]
        rows.append([ts, fmt_price(o), fmt_price(h), fmt_price(l), fmt_price(c), fmt_volume(vol)])

    md_table(["Time", "Open", "High", "Low", "Close", "Volume"], rows)


# ── Top ──────────────────────────────────────────────────────────────────────

def cmd_top(limit, sort_by):
    data = api_get(f"{COINGECKO_BASE}/coins/markets", {
        "vs_currency": "usd",
        "order": "market_cap_desc",
        "per_page": min(limit * 2, 250),
        "page": 1,
        "sparkline": "false",
        "price_change_percentage": "24h,7d",
    })

    if not data:
        print("未获取到排行数据")
        return

    if sort_by == "gainers":
        data.sort(key=lambda c: c.get("price_change_percentage_24h") or 0, reverse=True)
    elif sort_by == "losers":
        data.sort(key=lambda c: c.get("price_change_percentage_24h") or 0)

    data = data[:limit]

    title = "涨幅榜" if sort_by == "gainers" else "跌幅榜" if sort_by == "losers" else "市值排行"
    print(f"## {title} Top {limit}\n")

    rows = []
    for i, c in enumerate(data, 1):
        pct_24h = c.get("price_change_percentage_24h")
        pct_7d = c.get("price_change_percentage_7d_in_currency")
        mcap = c.get("market_cap") or 0
        rows.append([
            i,
            c["symbol"].upper(),
            fmt_price(c["current_price"]) if c.get("current_price") else "N/A",
            fmt_pct(pct_24h) if pct_24h is not None else "N/A",
            fmt_pct(pct_7d) if pct_7d is not None else "N/A",
            fmt_volume(mcap),
        ])

    md_table(["#", "Symbol", "Price", "24h%", "7d%", "Market Cap"], rows)


# ── Watch ────────────────────────────────────────────────────────────────────

def load_watchlist():
    if os.path.exists(WATCHLIST_PATH):
        with open(WATCHLIST_PATH, "r") as f:
            return json.load(f)
    return []


def save_watchlist(symbols):
    with open(WATCHLIST_PATH, "w") as f:
        json.dump(symbols, f, indent=2)


def cmd_watch(action=None, symbols=None):
    wl = load_watchlist()

    if action == "add" and symbols:
        added = []
        for s in symbols:
            s = s.upper()
            if s not in wl:
                wl.append(s)
                added.append(s)
        save_watchlist(wl)
        if added:
            print(f"已添加: {', '.join(added)}")
        print(f"\n**当前自选**: {', '.join(wl)}")
        return

    if action == "remove" and symbols:
        removed = []
        for s in symbols:
            s = s.upper()
            if s in wl:
                wl.remove(s)
                removed.append(s)
        save_watchlist(wl)
        if removed:
            print(f"已移除: {', '.join(removed)}")
        print(f"\n**当前自选**: {', '.join(wl) if wl else '(空)'}")
        return

    if not wl:
        print("自选股为空，使用 watch add BTC ETH 添加")
        return

    print(f"## 自选股行情\n")
    print(f"**自选列表**: {', '.join(wl)}\n")
    cmd_quote(wl)


# ── CLI ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="加密货币实时行情工具")
    sub = parser.add_subparsers(dest="command")

    p_quote = sub.add_parser("quote", help="批量查询实时行情")
    p_quote.add_argument("symbols", nargs="+", help="交易对，如 BTC ETH SOL")

    p_kline = sub.add_parser("kline", help="K线历史数据")
    p_kline.add_argument("symbol", help="交易对，如 BTC")
    p_kline.add_argument("--interval", "-i", default="1h", help="K线间隔: 1m,5m,15m,1h,4h,1d (默认 1h)")
    p_kline.add_argument("--limit", "-l", type=int, default=20, help="K线数量 (默认 20)")

    p_top = sub.add_parser("top", help="涨跌幅排行")
    p_top.add_argument("--limit", "-l", type=int, default=20, help="显示数量 (默认 20)")
    p_top.add_argument("--sort", "-s", choices=["gainers", "losers"], default="gainers", help="排序方式")

    p_watch = sub.add_parser("watch", help="自选股管理")
    p_watch.add_argument("action", nargs="?", choices=["add", "remove"], help="操作: add/remove")
    p_watch.add_argument("symbols", nargs="*", help="交易对")

    args = parser.parse_args()

    if args.command == "quote":
        cmd_quote(args.symbols)
    elif args.command == "kline":
        cmd_kline(args.symbol, args.interval, args.limit)
    elif args.command == "top":
        cmd_top(args.limit, args.sort)
    elif args.command == "watch":
        cmd_watch(args.action, args.symbols)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
