---
name: crypto-sentiment
description: 抓取推特币圈KOL最新推文并分析市场舆情。触发词：舆情、KOL、推特分析、sentiment、crypto twitter
user-invocable: true
argument-hint: [hours] | clips [--dir path] [--hours N] | kol [add|remove|list] [handles...]
allowed-tools: Bash(uv run *)
---

# 币圈 KOL 推特舆情分析

从推特大 V 获取最新加密货币相关推文，或读取 Obsidian Web Clipper 导出的 Markdown，由 Claude 进行情绪分析。

## 用法

将用户的请求转换为以下命令之一执行：

- **舆情抓取**: `uv run crypto_sentiment/sentiment.py fetch --hours 24`
- **剪藏读取**: `uv run crypto_sentiment/sentiment.py clips --dir ~/Obsidian/Clips --hours 24`
- **KOL 管理**:
  - `uv run crypto_sentiment/sentiment.py kol list`
  - `uv run crypto_sentiment/sentiment.py kol add @handle tag`
  - `uv run crypto_sentiment/sentiment.py kol remove @handle`

## 工作流程

1. 运行 `fetch` 命令获取 KOL 推文，或运行 `clips` 读取剪藏 Markdown
2. 脚本输出格式化后的原始数据
3. **你（Claude）负责分析**：阅读内容，判断市场情绪（看多/看空/中性），提取关键观点，统计热门币种，生成舆情报告

## 分析输出格式

请按以下格式输出舆情报告：

```
币圈 KOL 舆情快报 (最近 Xh)

整体情绪: 偏多/偏空/中性 (X% 看多 / X% 看空 / X% 中性)

看多观点:
- @xxx: 观点摘要 ...

看空观点:
- @yyy: 观点摘要 ...

中性/信息类:
- @zzz: 观点摘要 ...

热门提及币种: BTC(N次) ETH(N次) ...
关键事件: 如有重大新闻/事件，在此列出
```

## 参数说明

- `fetch`: 抓取推文，`--hours` 控制时间窗口（默认 24）
- `clips`: 读取 Obsidian Web Clipper 导出的 Markdown，支持 `--dir` 和 `--limit`
- `kol list`: 查看当前 KOL 列表
- `kol add @handle tag`: 添加 KOL，tag 可选：analyst/trader/onchain/media/whale
- `kol remove @handle`: 移除 KOL

## 数据源

- OpenRouter API + xAI Grok (带 X/Twitter 搜索插件)
- 需要环境变量 `OPENROUTER_API_KEY`
- Obsidian Web Clipper 导出的 Markdown（可选）
