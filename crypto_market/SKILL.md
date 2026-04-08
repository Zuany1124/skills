---
name: crypto-market
description: 查询加密货币实时行情、K线、涨跌榜、自选股。触发词：行情、价格、K线、涨跌、crypto、quote
user-invocable: true
argument-hint: [quote|kline|top|watch] [symbols...]
allowed-tools: Bash(uv run *)
---

# 加密货币实时行情

查询加密货币实时价格、K线数据、涨跌幅排行和自选股监控。

## 用法

将用户的请求转换为以下命令之一执行：

- **行情查询**: `uv run crypto-market/scripts/market.py quote BTC ETH SOL`
- **K线数据**: `uv run crypto-market/scripts/market.py kline BTC --interval 1h --limit 20`
- **涨跌排行**: `uv run crypto-market/scripts/market.py top --limit 20 --sort gainers`
- **自选股管理**:
  - `uv run crypto-market/scripts/market.py watch add BTC ETH`
  - `uv run crypto-market/scripts/market.py watch remove ETH`
  - `uv run crypto-market/scripts/market.py watch` (查看自选行情)

## 参数说明

- `quote`: 批量查询实时价格，支持多个 symbol
- `kline`: K线历史数据，`--interval` 支持 1m/5m/15m/1h/4h/1d，`--limit` 控制条数
- `top`: 涨跌幅排行，`--sort` 可选 gainers/losers，`--limit` 控制数量
- `watch`: 自选股管理，子命令 add/remove 或直接查看

## 数据源

- Binance API（行情、K线）
- CoinGecko API（排行榜）
