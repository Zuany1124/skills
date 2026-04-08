# crypto_sentiment

`crypto_sentiment` is a small Python skill for collecting and analyzing crypto / Web3 market sentiment from X and clipped web pages.

## What It Does

It supports two data input modes:

- `fetch`: query recent posts from a curated KOL list through OpenRouter + xAI search
- `clips`: read Markdown files exported by Obsidian Web Clipper for later analysis

This split is intentional:

- `fetch` is better for semi-automated collection from known accounts
- `clips` is better for manual research workflows, threads, founder posts, and pages that you save from the browser

## Obsidian Web Clipper Fit

The Obsidian Web Clipper project is a browser extension for capturing pages into Markdown, not a Python API for batch X scraping.

That means it is useful for this skill as:

- a manual intake layer
- a structured Markdown source
- a way to save tweet pages, thread pages, news pages, and founder posts into a local vault

It is not a strong replacement for:

- scheduled bulk collection of many X accounts
- rate-controlled API access
- stable machine-only ingestion pipelines

## Recommended Workflow

### Mode 1: KOL fetch

Use when you already know the X handles you want to monitor.

```bash
uv run crypto_sentiment/sentiment.py fetch --hours 24
```

### Mode 2: Clipper ingest

Use when you manually clip X pages, threads, blogs, or news into Obsidian.

```bash
uv run crypto_sentiment/sentiment.py clips --dir ~/Obsidian/Clips --hours 24
```

You can also set the default directory in `.env`:

```bash
CLIPPER_EXPORT_DIR=~/Obsidian/Clips
```

Then run:

```bash
uv run crypto_sentiment/sentiment.py clips --hours 24
```

## Agent Compatibility

This skill is easiest to use in agents that support markdown skill files plus shell execution.

### Claude Code

Usable, provided the agent can:

- read `SKILL.md`
- run `uv run crypto_sentiment/sentiment.py ...`
- access your `.env` and local clip directory

### OpenClaw

Potentially usable if its skill format and shell tool permissions are compatible with this repo's markdown skill structure.

The Python script itself is portable. The compatibility question is mainly about:

- whether `SKILL.md` frontmatter is recognized
- whether the agent exposes shell execution
- whether local file access is allowed for the clip directory
- whether outbound network access is allowed for OpenRouter calls

## Current Limits

- `fetch` depends on OpenRouter and the selected model/plugin behavior
- `clips` depends on you clipping pages locally first
- the analysis step is still performed by the coding agent after the script outputs raw content
