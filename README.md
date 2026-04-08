# Crypto Skills

一组面向加密货币研究与交易监控的本地 skills，主要用于行情查询、KOL / X 信息收集与舆情分析。所有脚本都基于 Python，通过 `uv` 运行。

## Skills

| Skill | 简介 | 主要能力 | 运行文件 |
|---|---|---|---|
| `crypto_market` | 实时加密货币行情查询工具 | 实时价格、K 线、涨跌榜、自选列表 | `crypto_market/market.py` |
| `crypto_sentiment` | 加密货币舆情分析工具 | 抓取 KOL 推文、读取 Obsidian Clipper Markdown、输出分析素材 | `crypto_sentiment/sentiment.py` |
| `polymarket_sentiment` | Polymarket 市场情绪分析工具 | 全站关键词搜索、活跃市场筛选、Markdown 深度分析报告 | `polymarket_sentiment/sentiment.py` |

## 使用方法

| Skill | 用法 |
|---|---|
| `crypto_market` | `uv run crypto_market/market.py quote BTC ETH` |
| `crypto_market` | `uv run crypto_market/market.py kline BTC --interval 4h --limit 20` |
| `crypto_market` | `uv run crypto_market/market.py top --sort gainers --limit 10` |
| `crypto_market` | `uv run crypto_market/market.py watch add BTC ETH` |
| `crypto_sentiment` | `uv run crypto_sentiment/sentiment.py fetch --hours 24` |
| `crypto_sentiment` | `uv run crypto_sentiment/sentiment.py clips --dir ~/Obsidian/Clips --hours 24` |
| `crypto_sentiment` | `uv run crypto_sentiment/sentiment.py kol list` |
| `crypto_sentiment` | `uv run crypto_sentiment/sentiment.py kol add @someone trader` |
| `polymarket_sentiment` | `uv run polymarket_sentiment/sentiment.py search ethereum` |
| `polymarket_sentiment` | `uv run polymarket_sentiment/sentiment.py report ethereum --limit 20` |
