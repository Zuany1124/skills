#!/usr/bin/env python3
# /// script
# dependencies = ["requests"]
# ///
"""Polymarket 全站关键词市场情绪分析工具。"""

import argparse
import json
import math
import sys
from datetime import datetime, timezone

import requests

GAMMA_BASE = "https://gamma-api.polymarket.com"
TIMEOUT = 20
DEFAULT_LIMIT = 20
SEARCH_FETCH_LIMIT = 100


def api_get(path, params=None):
    url = f"{GAMMA_BASE}{path}"
    try:
        resp = requests.get(url, params=params, timeout=TIMEOUT)
        resp.raise_for_status()
        return resp.json()
    except requests.exceptions.Timeout:
        print(f"错误: 请求超时 ({url})", file=sys.stderr)
        sys.exit(1)
    except requests.exceptions.HTTPError as exc:
        body = exc.response.text[:300] if exc.response is not None else ""
        status = exc.response.status_code if exc.response is not None else "unknown"
        print(f"错误: HTTP {status} - {body}", file=sys.stderr)
        sys.exit(1)
    except requests.exceptions.RequestException as exc:
        print(f"错误: 网络请求失败 - {exc}", file=sys.stderr)
        sys.exit(1)


def to_float(value, default=0.0):
    if value is None or value == "":
        return default
    if isinstance(value, (int, float)):
        return float(value)
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def parse_dt(value):
    if not value:
        return None
    if isinstance(value, datetime):
        return value
    text = str(value).strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        return None


def fmt_money(value):
    amount = to_float(value)
    if amount >= 1e9:
        return f"${amount / 1e9:.2f}B"
    if amount >= 1e6:
        return f"${amount / 1e6:.2f}M"
    if amount >= 1e3:
        return f"${amount / 1e3:.2f}K"
    return f"${amount:.2f}"


def fmt_pct(value):
    number = to_float(value)
    sign = "+" if number >= 0 else ""
    return f"{sign}{number * 100:.1f}%"


def fmt_prob(value):
    return f"{to_float(value) * 100:.1f}%"


def fmt_days_left(value):
    dt = parse_dt(value)
    if not dt:
        return "N/A"
    now = datetime.now(timezone.utc)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    days = (dt - now).total_seconds() / 86400
    if days < 0:
        return "已到期"
    if days < 1:
        hours = max(int(days * 24), 0)
        return f"{hours}h"
    return f"{math.ceil(days)}d"


def md_table(headers, rows):
    print("| " + " | ".join(headers) + " |")
    print("|" + "|".join("---" for _ in headers) + "|")
    for row in rows:
        cells = [str(cell).replace("|", "\\|") for cell in row]
        print("| " + " | ".join(cells) + " |")


def outcome_prices_from_market(market):
    tokens = market.get("tokens")
    if isinstance(tokens, list) and tokens:
        outcomes = []
        for token in tokens:
            outcomes.append({
                "outcome": token.get("outcome") or token.get("name") or "Unknown",
                "price": to_float(token.get("price")),
            })
        if outcomes:
            return outcomes

    raw = market.get("outcomePrices") or market.get("outcome_prices")
    outcomes = market.get("outcomes")
    if isinstance(raw, dict):
        return [{"outcome": key, "price": to_float(value)} for key, value in raw.items()]
    if isinstance(raw, str):
        try:
            decoded = json.loads(raw)
            if isinstance(decoded, dict):
                return [{"outcome": key, "price": to_float(value)} for key, value in decoded.items()]
            if isinstance(decoded, list):
                outcome_names = []
                if isinstance(outcomes, str):
                    try:
                        outcome_names = json.loads(outcomes)
                    except json.JSONDecodeError:
                        outcome_names = [part.strip() for part in outcomes.split(",") if part.strip()]
                return [
                    {
                        "outcome": outcome_names[idx] if idx < len(outcome_names) else f"Outcome {idx + 1}",
                        "price": to_float(price),
                    }
                    for idx, price in enumerate(decoded)
                ]
        except json.JSONDecodeError:
            pass
    return []


def dominant_outcome(prices):
    if not prices:
        return ("N/A", 0.0)
    best = max(prices, key=lambda item: item["price"])
    return (best["outcome"], best["price"])


def normalize_market(market):
    prices = outcome_prices_from_market(market)
    top_outcome, top_prob = dominant_outcome(prices)
    question = market.get("question") or market.get("title") or ""
    status = str(market.get("status") or "").lower()
    active = bool(market.get("active", status == "open"))
    closed = bool(market.get("closed", status == "closed"))

    return {
        "id": market.get("id"),
        "slug": market.get("slug") or market.get("market_slug"),
        "question": question,
        "category": market.get("category") or "N/A",
        "active": active,
        "closed": closed,
        "end_date": market.get("endDate") or market.get("end_date_iso") or market.get("endDateIso"),
        "liquidity": to_float(market.get("liquidity") or market.get("liquidityNum") or market.get("liquidity_num")),
        "volume": to_float(market.get("volume") or market.get("volumeNum") or market.get("volume_num")),
        "volume24hr": to_float(market.get("volume24hr") or market.get("volume24hrClob") or market.get("volume24hrAmm")),
        "open_interest": to_float(market.get("openInterest") or market.get("open_interest")),
        "spread": to_float(market.get("spread")),
        "one_hour_change": to_float(market.get("oneHourPriceChange") or market.get("one_hour_price_change")),
        "one_day_change": to_float(market.get("oneDayPriceChange") or market.get("one_day_price_change")),
        "one_week_change": to_float(market.get("oneWeekPriceChange") or market.get("one_week_price_change")),
        "competitive": to_float(market.get("competitive")),
        "top_outcome": top_outcome,
        "top_probability": top_prob,
        "prices": prices,
    }


def keyword_match(query, text):
    terms = [term for term in query.lower().split() if term]
    haystack = (text or "").lower()
    return all(term in haystack for term in terms)


def search_markets(query, limit):
    raw = api_get("/markets", {
        "query": query,
        "closed": "false",
        "limit": min(SEARCH_FETCH_LIMIT, max(limit * 4, 40)),
    })
    items = raw.get("markets") if isinstance(raw, dict) else raw
    if not isinstance(items, list):
        return []

    results = []
    for market in items:
        text = " ".join(
            str(part) for part in [market.get("title"), market.get("question")] if part
        )
        if not keyword_match(query, text):
            continue
        normalized = normalize_market(market)
        if not normalized["active"] or normalized["closed"]:
            continue
        results.append(normalized)
    return results


def fetch_market_detail(slug):
    if not slug:
        return None
    detail = api_get(f"/markets/slug/{slug}", {"include_tag": "true"})
    if not isinstance(detail, dict):
        return None
    return normalize_market(detail)


def enrich_markets(markets, limit):
    detailed = []
    for market in markets[:limit]:
        detailed_market = fetch_market_detail(market["slug"])
        detailed.append(detailed_market or market)
    return detailed


def score_market(market):
    attention = market["volume24hr"] * 0.55 + market["open_interest"] * 0.30 + market["liquidity"] * 0.15
    momentum = market["one_hour_change"] * 0.25 + market["one_day_change"] * 0.50 + market["one_week_change"] * 0.25
    quality = market["liquidity"] - market["spread"] * 10000
    return {
        "attention": attention,
        "momentum": momentum,
        "quality": quality,
        "combined": attention + momentum * 10000 + quality * 0.05,
    }


def attach_scores(markets):
    enriched = []
    for market in markets:
        item = dict(market)
        item["scores"] = score_market(market)
        enriched.append(item)
    return enriched


def sort_markets(markets):
    return sorted(markets, key=lambda item: item["scores"]["combined"], reverse=True)


def summarize_direction(markets):
    bullish = []
    bearish = []
    debate = []
    watch = []

    for market in markets:
        if market["spread"] >= 0.08 or market["liquidity"] < 5000:
            watch.append(market)
        if market["one_day_change"] >= 0.03:
            bullish.append(market)
        elif market["one_day_change"] <= -0.03:
            bearish.append(market)
        if abs(market["one_day_change"]) < 0.015 and market["spread"] >= 0.04:
            debate.append(market)

    return bullish[:3], bearish[:3], debate[:3], watch[:3]


def market_bullets(markets):
    lines = []
    for market in markets:
        lines.append(
            f"- `{market['top_outcome']}` {fmt_prob(market['top_probability'])} | "
            f"{market['question']} | 24h {fmt_pct(market['one_day_change'])} | "
            f"Vol24h {fmt_money(market['volume24hr'])}"
        )
    return lines or ["- 无明显样本"]


def risk_notes(markets):
    notes = []
    low_liquidity = [m for m in markets if m["liquidity"] < 5000][:3]
    wide_spread = [m for m in markets if m["spread"] >= 0.08][:3]
    near_expiry = [m for m in markets if fmt_days_left(m["end_date"]).endswith("h")][:3]

    if low_liquidity:
        notes.append("低流动性市场可能放大价格噪音:")
        notes.extend(f"- {m['question']} ({fmt_money(m['liquidity'])})" for m in low_liquidity)
    if wide_spread:
        notes.append("点差偏大的市场说明定价质量一般:")
        notes.extend(f"- {m['question']} (spread {fmt_pct(m['spread'])})" for m in wide_spread)
    if near_expiry:
        notes.append("临近结算的市场更容易出现最后阶段波动:")
        notes.extend(f"- {m['question']} ({fmt_days_left(m['end_date'])})" for m in near_expiry)

    if not notes:
        notes.append("- 当前样本整体流动性与点差尚可，未见明显结构性风险。")
    return notes


def deep_conclusion(query, markets):
    if not markets:
        return ["- 当前没有足够市场样本形成结论。"]

    avg_day_change = sum(m["one_day_change"] for m in markets) / len(markets)
    total_vol = sum(m["volume24hr"] for m in markets)
    avg_spread = sum(m["spread"] for m in markets) / len(markets)
    leaders = ", ".join(m["slug"] or m["question"][:24] for m in markets[:3])

    mood = "偏强" if avg_day_change > 0.02 else "偏弱" if avg_day_change < -0.02 else "分歧"
    quality = "较高" if avg_spread < 0.03 else "一般" if avg_spread < 0.06 else "偏低"

    return [
        f"- 关键词 `{query}` 对应的 Polymarket 市场整体情绪为 **{mood}**，主要由头部市场驱动。",
        f"- 样本市场 24h 总成交约 {fmt_money(total_vol)}，说明当前关注度 {'较高' if total_vol >= 1e6 else '中等'}。",
        f"- 定价质量 **{quality}**，平均点差约 {fmt_pct(avg_spread)}，需要警惕低流动性市场放大噪音。",
        f"- 当前最重要的定价中心集中在: {leaders}。",
        "- 这份报告更接近市场共识扫描，而不是社交媒体舆情本身；适合用来判断资金正在如何定价同一主题。",
    ]


def cmd_search(query, limit):
    markets = attach_scores(search_markets(query, limit))
    markets = sort_markets(markets)[:limit]

    print(f"# Polymarket 搜索结果: {query}\n")
    print(f"- **活跃市场数**: {len(markets)}")
    print()

    if not markets:
        print("未找到匹配的活跃市场。")
        return

    rows = []
    for market in markets:
        rows.append([
            market["question"],
            market["top_outcome"],
            fmt_prob(market["top_probability"]),
            fmt_money(market["volume24hr"]),
            fmt_money(market["open_interest"]),
            fmt_pct(market["spread"]),
            market["slug"] or "N/A",
        ])
    md_table(["Question", "Top", "Prob", "Vol24h", "OI", "Spread", "Slug"], rows)


def cmd_report(query, limit):
    base_markets = search_markets(query, limit)
    if not base_markets:
        print(f"# Polymarket 市场情绪报告: {query}\n")
        print("未找到匹配的活跃市场。")
        return

    markets = attach_scores(enrich_markets(sort_markets(attach_scores(base_markets)), limit))
    markets = sort_markets(markets)[:limit]

    total_vol = sum(m["volume24hr"] for m in markets)
    total_oi = sum(m["open_interest"] for m in markets)
    avg_spread = sum(m["spread"] for m in markets) / len(markets)
    bullish, bearish, debate, watch = summarize_direction(markets)

    print(f"# Polymarket 市场情绪报告: {query}\n")

    print("## 关键词概览\n")
    print(f"- **样本市场数**: {len(markets)}")
    print(f"- **24h 总成交**: {fmt_money(total_vol)}")
    print(f"- **总 Open Interest**: {fmt_money(total_oi)}")
    print(f"- **平均 Spread**: {fmt_pct(avg_spread)}")
    print(f"- **生成时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()

    print("## 最高关注市场\n")
    rows = []
    for market in markets[:10]:
        rows.append([
            market["question"],
            f"{market['top_outcome']} {fmt_prob(market['top_probability'])}",
            fmt_pct(market["one_hour_change"]),
            fmt_pct(market["one_day_change"]),
            fmt_pct(market["one_week_change"]),
            fmt_money(market["volume24hr"]),
            fmt_money(market["open_interest"]),
            fmt_pct(market["spread"]),
            fmt_days_left(market["end_date"]),
        ])
    md_table(["Question", "Pricing", "1h", "24h", "7d", "Vol24h", "OI", "Spread", "Left"], rows)
    print()

    print("## 情绪方向\n")
    print("偏强市场:")
    for line in market_bullets(bullish):
        print(line)
    print("\n偏弱市场:")
    for line in market_bullets(bearish):
        print(line)
    print("\n分歧市场:")
    for line in market_bullets(debate):
        print(line)
    print()

    print("## 市场结构\n")
    structure_lines = [
        f"- 头部市场贡献了主要热度，前 3 个市场的 24h 成交合计为 {fmt_money(sum(m['volume24hr'] for m in markets[:3]))}。",
        f"- 样本平均点差为 {fmt_pct(avg_spread)}，说明当前定价质量 {'较强' if avg_spread < 0.03 else '中等' if avg_spread < 0.06 else '偏弱'}。",
        f"- 头部市场的主导 outcome 多集中在 `{markets[0]['top_outcome']}` 等高概率结果，说明资金在持续向更明确的一侧聚集。" if markets else "- 无法形成结构判断。",
        "- 若 24h 动量与 7d 动量一致，通常说明短中期趋势一致；若两者背离，则更接近事件驱动的短时噪音。",
    ]
    for line in structure_lines:
        print(line)
    print()

    print("## 风险提示\n")
    for line in risk_notes(markets):
        print(line)
    print()

    print("## 深度结论\n")
    for line in deep_conclusion(query, markets):
        print(line)


def main():
    parser = argparse.ArgumentParser(description="Polymarket 全站关键词市场情绪分析")
    sub = parser.add_subparsers(dest="command")

    p_search = sub.add_parser("search", help="搜索相关活跃市场")
    p_search.add_argument("query", help="关键词，如 ethereum")
    p_search.add_argument("--limit", "-l", type=int, default=DEFAULT_LIMIT, help="显示数量，默认 20")

    p_report = sub.add_parser("report", help="输出 Markdown 深度分析报告")
    p_report.add_argument("query", help="关键词，如 ethereum")
    p_report.add_argument("--limit", "-l", type=int, default=DEFAULT_LIMIT, help="分析市场数量，默认 20")

    args = parser.parse_args()

    if args.command == "search":
        cmd_search(args.query, args.limit)
    elif args.command == "report":
        cmd_report(args.query, args.limit)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
