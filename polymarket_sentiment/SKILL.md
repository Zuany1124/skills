---
name: polymarket-sentiment
description: 基于 Polymarket 全站市场做关键词搜索与深度市场情绪分析。触发词：polymarket、预测市场、关键词搜索、市场情绪
user-invocable: true
argument-hint: search <query> | report <query> [--limit N]
allowed-tools: Bash(uv run *)
---

# Polymarket 市场情绪分析

基于 Polymarket 全站公开市场做关键词搜索，输出 Markdown 深度分析报告。

## 用法

将用户的请求转换为以下命令之一执行：

- **关键词搜索**: `uv run polymarket_sentiment/sentiment.py search ethereum`
- **深度报告**: `uv run polymarket_sentiment/sentiment.py report ethereum`
- **限制数量**: `uv run polymarket_sentiment/sentiment.py report trump --limit 30`

## 工作流程

1. 根据关键词在 Polymarket 全站搜索相关市场
2. 仅保留 `active/open` 市场
3. 拉取前 N 个市场的详细数据
4. 输出 Markdown 报告，包含热度、方向、结构和风险分析

## 分析输出格式

请按以下结构使用脚本输出结果继续分析：

```text
Polymarket 市场情绪报告: <query>

## 关键词概览
...

## 最高关注市场
...

## 情绪方向
...

## 市场结构
...

## 风险提示
...

## 深度结论
...
```

## 参数说明

- `search`: 搜索市场并输出简表
- `report`: 生成 Markdown 深度分析报告
- `--limit`: 默认 `20`

## 数据源

- Polymarket Gamma API（市场发现与详情）

