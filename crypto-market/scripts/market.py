#!/usr/bin/env python3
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
    """格式化价格显示"""
    p = float(price)
    if p >= 1:
        return f"${p:,.2f}"
    elif p >= 0.01:
        return f"${p:.4f}"
    else:
        return f"${p:.8f}"


def fmt_pct(pct):
    """格式化百分比，带颜色"""
    p = float(pct)
    sign = "+" if p >= 0 else ""
    color = "\033[32m" if p >= 0 else "\033[31m"
    reset = "\033[0m"
    return f"{color}{sign}{p:.2f}%{reset}"


def fmt_volume(vol):
    """格式化成交量"""
    v = float(vol)
    if v >= 1e9:
        return f"${v/1e9:.2f}B"
    elif v >= 1e6:
        return f"${v/1e6:.2f}M"
    elif v >= 1e3:
        return f"${v/1e3:.2f}K"
    return f"${v:.2f}"


def api_get(url, params=None):
    """统一请求封装"""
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


# ── Quote ────────────────────────────────────────────────────────────────────

def cmd_quote(symbols):
    """批量查询实时行情"""
    if not symbols:
        print("请提供至少一个交易对，例如: quote BTC ETH SOL")
        return

    # 转为 Binance 交易对格式
    pairs = [s.upper() + "USDT" for s in symbols]
    data = api_get(f"{BINANCE_BASE}/api/v3/ticker/24hr")

    # 过滤目标交易对
    pair_set = set(pairs)
    results = [t for t in data if t["symbol"] in pair_set]

    if not results:
        print(f"未找到交易对: {', '.join(symbols)}")
        return

    # 按输入顺序排列
    order = {p: i for i, p in enumerate(pairs)}
    results.sort(key=lambda t: order.get(t["symbol"], 999))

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

    headers = ["Symbol", "Price", "24h%", "Volume(USDT)", "High", "Low"]
    print(tabulate(rows, headers=headers, tablefmt="simple"))


# ── Kline ────────────────────────────────────────────────────────────────────

VALID_INTERVALS = {"1m", "5m", "15m", "1h", "4h", "1d"}


def ascii_chart(closes, height=10):
    """简易 ASCII 走势图"""
    if len(closes) < 2:
        return ""
    mn, mx = min(closes), max(closes)
    spread = mx - mn if mx != mn else 1
    lines = []
    for row in range(height, -1, -1):
        threshold = mn + spread * row / height
        line = ""
        for c in closes:
            if c >= threshold:
                line += "█"
            else:
                line += " "
        price_label = f" {fmt_price(threshold)}" if row in (0, height // 2, height) else ""
        lines.append(line + price_label)
    return "\n".join(lines)


def cmd_kline(symbol, interval, limit):
    """查询K线历史数据"""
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

    rows = []
    closes = []
    for k in data:
        ts = datetime.fromtimestamp(k[0] / 1000).strftime("%m-%d %H:%M")
        o, h, l, c, vol = k[1], k[2], k[3], k[4], k[5]
        closes.append(float(c))
        rows.append([ts, fmt_price(o), fmt_price(h), fmt_price(l), fmt_price(c), fmt_volume(vol)])

    headers = ["Time", "Open", "High", "Low", "Close", "Volume"]
    print(f"\n{symbol.upper()}/USDT  {interval}  最近{limit}根K线")
    print(tabulate(rows, headers=headers, tablefmt="simple"))

    # ASCII 走势图
    print(f"\n{'─' * 40} 走势图 {'─' * 40}")
    print(ascii_chart(closes, height=12))
    print()


# ── Top ──────────────────────────────────────────────────────────────────────

def cmd_top(limit, sort_by):
    """涨跌幅排行"""
    data = api_get(f"{COINGECKO_BASE}/coins/markets", {
        "vs_currency": "usd",
        "order": "market_cap_desc",
        "per_page": min(limit * 2, 250),  # 多取一些以便排序后截取
        "page": 1,
        "sparkline": "false",
        "price_change_percentage": "24h,7d",
    })

    if not data:
        print("未获取到排行数据")
        return

    # 排序
    if sort_by == "gainers":
        data.sort(key=lambda c: c.get("price_change_percentage_24h") or 0, reverse=True)
    elif sort_by == "losers":
        data.sort(key=lambda c: c.get("price_change_percentage_24h") or 0)

    data = data[:limit]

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

    title = "涨幅榜" if sort_by == "gainers" else "跌幅榜" if sort_by == "losers" else "市值排行"
    headers = ["#", "Symbol", "Price", "24h%", "7d%", "Market Cap"]
    print(f"\n{title} Top {limit}")
    print(tabulate(rows, headers=headers, tablefmt="simple"))


# ── Watch ────────────────────────────────────────────────────────────────────

def load_watchlist():
    """加载自选股列表"""
    if os.path.exists(WATCHLIST_PATH):
        with open(WATCHLIST_PATH, "r") as f:
            return json.load(f)
    return []


def save_watchlist(symbols):
    """保存自选股列表"""
    with open(WATCHLIST_PATH, "w") as f:
        json.dump(symbols, f, indent=2)


def cmd_watch(action=None, symbols=None):
    """自选股管理"""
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
        print(f"当前自选: {', '.join(wl)}")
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
        print(f"当前自选: {', '.join(wl) if wl else '(空)'}")
        return

    # 无子命令 → 显示自选行情
    if not wl:
        print("自选股为空，使用 watch add BTC ETH 添加")
        return

    print(f"自选股: {', '.join(wl)}\n")
    cmd_quote(wl)


# ── CLI ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="加密货币实时行情工具")
    sub = parser.add_subparsers(dest="command")

    # quote
    p_quote = sub.add_parser("quote", help="批量查询实时行情")
    p_quote.add_argument("symbols", nargs="+", help="交易对，如 BTC ETH SOL")

    # kline
    p_kline = sub.add_parser("kline", help="K线历史数据")
    p_kline.add_argument("symbol", help="交易对，如 BTC")
    p_kline.add_argument("--interval", "-i", default="1h", help="K线间隔: 1m,5m,15m,1h,4h,1d (默认 1h)")
    p_kline.add_argument("--limit", "-l", type=int, default=20, help="K线数量 (默认 20)")

    # top
    p_top = sub.add_parser("top", help="涨跌幅排行")
    p_top.add_argument("--limit", "-l", type=int, default=20, help="显示数量 (默认 20)")
    p_top.add_argument("--sort", "-s", choices=["gainers", "losers"], default="gainers", help="排序方式")

    # watch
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
