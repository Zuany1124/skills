#!/usr/bin/env python3
# /// script
# dependencies = ["requests"]
# ///
"""币圈 KOL 推特舆情抓取工具 - 通过 OpenRouter + xAI 搜索推特"""

import argparse
import json
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

import requests


def load_env_file(path):
    """手动加载 .env 文件，避免依赖 python-dotenv"""
    if not os.path.exists(path):
        return
    with open(path, "r") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key = key.strip()
            value = value.strip().strip("'\"")
            if key and key not in os.environ:
                os.environ[key] = value


SKILL_DIR = os.path.dirname(__file__)
load_env_file(os.path.join(SKILL_DIR, ".env"))

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
CLIPPER_EXPORT_DIR = os.getenv("CLIPPER_EXPORT_DIR")
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
MODEL = "x-ai/grok-4.1-fast"
KOL_LIST_PATH = os.path.join(SKILL_DIR, "kol_list.json")
TIMEOUT = 60
BATCH_SIZE = 10  # allowed_x_handles 最多 10 个


# ── KOL 管理 ────────────────────────────────────────────────────────────────

def load_kols():
    with open(KOL_LIST_PATH, "r") as f:
        return json.load(f)


def save_kols(data):
    with open(KOL_LIST_PATH, "w") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def cmd_kol_list():
    data = load_kols()
    kols = data["kols"]
    if not kols:
        print("KOL 列表为空")
        return
    print(f"## KOL 列表 ({len(kols)} 人)\n")
    print("| Handle | 名称 | 分类 | 语言 |")
    print("|--------|------|------|------|")
    for k in kols:
        print(f"| @{k['handle']} | {k['name']} | {k['tag']} | {k['lang']} |")


def cmd_kol_add(handle, tag="analyst"):
    handle = handle.lstrip("@")
    data = load_kols()
    for k in data["kols"]:
        if k["handle"].lower() == handle.lower():
            print(f"@{handle} 已在列表中")
            return
    data["kols"].append({
        "handle": handle,
        "name": handle,
        "tag": tag,
        "lang": "en",
    })
    save_kols(data)
    print(f"已添加 @{handle} [{tag}]")


def cmd_kol_remove(handle):
    handle = handle.lstrip("@")
    data = load_kols()
    before = len(data["kols"])
    data["kols"] = [k for k in data["kols"] if k["handle"].lower() != handle.lower()]
    if len(data["kols"]) < before:
        save_kols(data)
        print(f"已移除 @{handle}")
    else:
        print(f"@{handle} 不在列表中")


# ── 推文抓取 ─────────────────────────────────────────────────────────────────

def fetch_batch(handles, hours):
    """调用 OpenRouter xAI 搜索一批 KOL 的推文"""
    if not OPENROUTER_API_KEY:
        print("错误: 未设置 OPENROUTER_API_KEY，请在 .env 文件中配置", file=sys.stderr)
        sys.exit(1)

    now = datetime.utcnow()
    from_date = (now - timedelta(hours=hours)).strftime("%Y-%m-%d")
    to_date = now.strftime("%Y-%m-%d")

    handle_list = ", ".join(f"@{h}" for h in handles)
    prompt = (
        f"Search and collect the most recent tweets from these crypto KOLs: {handle_list}. "
        f"Focus on tweets about cryptocurrency market analysis, trading signals, market sentiment, "
        f"price predictions, on-chain data insights, and major crypto events. "
        f"For each tweet found, output in this exact markdown format:\n\n"
        f"### @handle\n"
        f"**Time**: tweet time\n\n"
        f"> full tweet text\n\n"
        f"---\n\n"
        f"Include as many relevant tweets as possible from the last {hours} hours. "
        f"Skip retweets of others, ads, and non-crypto content. "
        f"Keep the original language of each tweet (do not translate)."
    )

    payload = {
        "model": MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "plugins": [{"id": "web"}],
        "x_search_filter": {
            "allowed_x_handles": handles,
            "from_date": from_date,
            "to_date": to_date,
        },
        "max_tokens": 4096,
    }

    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://github.com/crypto-sentiment",
    }

    try:
        resp = requests.post(OPENROUTER_URL, json=payload, headers=headers, timeout=TIMEOUT)
        resp.raise_for_status()
        result = resp.json()
        content = result["choices"][0]["message"]["content"]
        return content
    except requests.exceptions.Timeout:
        print(f"警告: 请求超时 (batch: {handle_list})", file=sys.stderr)
        return None
    except requests.exceptions.HTTPError as e:
        print(f"警告: HTTP {e.response.status_code} - {e.response.text[:300]}", file=sys.stderr)
        return None
    except (KeyError, IndexError) as e:
        print(f"警告: 响应解析失败 - {e}", file=sys.stderr)
        return None
    except requests.exceptions.RequestException as e:
        print(f"警告: 网络请求失败 - {e}", file=sys.stderr)
        return None


def cmd_fetch(hours):
    """抓取所有 KOL 的推文"""
    data = load_kols()
    kols = data["kols"]

    if not kols:
        print("KOL 列表为空，请先添加 KOL")
        return

    handles = [k["handle"] for k in kols]
    batches = [handles[i:i + BATCH_SIZE] for i in range(0, len(handles), BATCH_SIZE)]

    print(f"# 币圈 KOL 推特舆情数据\n")
    print(f"- **时间范围**: 最近 {hours} 小时")
    print(f"- **KOL 数量**: {len(kols)}")
    print(f"- **抓取批次**: {len(batches)}")
    print(f"- **数据源**: OpenRouter + xAI X Search")
    print(f"- **抓取时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()

    for i, batch in enumerate(batches, 1):
        batch_names = ", ".join(f"@{h}" for h in batch)
        print(f"## 批次 {i}/{len(batches)}\n", file=sys.stderr)

        result = fetch_batch(batch, hours)
        if result:
            print(result)
            print()
        else:
            print(f"> **批次 {i} 抓取失败** ({batch_names})，已跳过\n")

    print("---\n")
    print("*数据抓取完毕，请根据以上推文内容进行舆情分析。*")


def iter_recent_clip_files(directory, hours):
    root = Path(directory).expanduser()
    if not root.exists():
        print(f"错误: 目录不存在: {root}", file=sys.stderr)
        sys.exit(1)
    if not root.is_dir():
        print(f"错误: 不是目录: {root}", file=sys.stderr)
        sys.exit(1)

    cutoff = datetime.now().timestamp() - hours * 3600
    files = []
    for path in root.rglob("*.md"):
        try:
            if path.stat().st_mtime >= cutoff:
                files.append(path)
        except OSError:
            continue

    files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return files


def cmd_clips(hours, directory=None, limit=20):
    """读取 Obsidian Web Clipper 生成的 Markdown，用于后续分析。"""
    clip_dir = directory or CLIPPER_EXPORT_DIR
    if not clip_dir:
        print(
            "错误: 请通过 --dir 指定剪藏目录，或在 .env 中配置 CLIPPER_EXPORT_DIR",
            file=sys.stderr,
        )
        sys.exit(1)

    files = iter_recent_clip_files(clip_dir, hours)
    if not files:
        print(f"最近 {hours} 小时内未找到 Markdown 剪藏文件")
        return

    selected = files[:limit]
    print("# Web3 / KOL 剪藏数据\n")
    print(f"- **时间范围**: 最近 {hours} 小时")
    print(f"- **剪藏目录**: {Path(clip_dir).expanduser()}")
    print(f"- **文件数量**: {len(selected)} / {len(files)}")
    print(f"- **来源**: Obsidian Web Clipper 导出的 Markdown")
    print(f"- **读取时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()

    for path in selected:
        try:
            content = path.read_text(encoding="utf-8").strip()
        except OSError as exc:
            print(f"> **读取失败**: {path} ({exc})\n")
            continue

        modified = datetime.fromtimestamp(path.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")
        print(f"## {path.stem}\n")
        print(f"- **文件**: {path}")
        print(f"- **修改时间**: {modified}\n")
        print(content)
        print("\n---\n")

    print("*数据读取完毕，请根据以上剪藏内容进行舆情分析。*")


# ── CLI ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="币圈 KOL 推特舆情工具")
    sub = parser.add_subparsers(dest="command")

    p_fetch = sub.add_parser("fetch", help="抓取 KOL 推文")
    p_fetch.add_argument("--hours", "-t", type=int, default=24, help="时间窗口(小时), 默认 24")

    p_clips = sub.add_parser("clips", help="读取 Obsidian Web Clipper 导出的 Markdown")
    p_clips.add_argument("--hours", "-t", type=int, default=24, help="时间窗口(小时), 默认 24")
    p_clips.add_argument("--dir", "-d", help="剪藏 Markdown 所在目录")
    p_clips.add_argument("--limit", "-l", type=int, default=20, help="最多读取文件数, 默认 20")

    p_kol = sub.add_parser("kol", help="KOL 列表管理")
    kol_sub = p_kol.add_subparsers(dest="kol_action")

    kol_sub.add_parser("list", help="查看 KOL 列表")

    p_add = kol_sub.add_parser("add", help="添加 KOL")
    p_add.add_argument("handle", help="推特用户名，如 @someone")
    p_add.add_argument("tag", nargs="?", default="analyst",
                       choices=["analyst", "trader", "onchain", "media", "whale"],
                       help="分类标签")

    p_rm = kol_sub.add_parser("remove", help="移除 KOL")
    p_rm.add_argument("handle", help="推特用户名")

    args = parser.parse_args()

    if args.command == "fetch":
        cmd_fetch(args.hours)
    elif args.command == "clips":
        cmd_clips(args.hours, args.dir, args.limit)
    elif args.command == "kol":
        if args.kol_action == "list":
            cmd_kol_list()
        elif args.kol_action == "add":
            cmd_kol_add(args.handle, args.tag)
        elif args.kol_action == "remove":
            cmd_kol_remove(args.handle)
        else:
            cmd_kol_list()
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
