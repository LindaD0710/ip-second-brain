#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
通用「第二大脑」语料库索引生成脚本（零外部依赖，仅使用 Python 标准库）。

用法：
  python3 scripts/generate_index.py [vault路径，默认 ./vault]

功能：
  1. 扫描 vault/ 下的 stories.md / opinions.md / insights.md / quotes.md / dialogues.md
  2. 统计各类素材条数、最新编号，以及带 [待核] / [慎用] 标记的条目
  3. 按 [标签] 自动聚类，生成 vault/index.md 速查索引
"""

from __future__ import annotations

import re
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

MATERIAL_FILES = [
    ("S", "真实故事", "stories.md"),
    ("O", "核心观点", "opinions.md"),
    ("I", "行业判断", "insights.md"),
    ("Q", "原话金句", "quotes.md"),
    ("D", "高价值问答", "dialogues.md"),
]

ENTRY_RE = re.compile(r"^###\s+([SOIQD])-(\d+)[：:]\s*(.+)$")
TAG_RE = re.compile(r"\[([^\[\]]+)\]")


def parse_file(path: Path) -> list[dict]:
    if not path.exists():
        return []
    entries = []
    cur = None
    for line in path.read_text(encoding="utf-8").splitlines():
        m = ENTRY_RE.match(line.strip())
        if m:
            if cur:
                entries.append(cur)
            cur = {
                "code": f"{m.group(1)}-{m.group(2)}",
                "num": int(m.group(2)),
                "title": m.group(3).strip(),
                "source": "",
                "tags": [],
                "flags": [],
            }
            continue
        if cur is None:
            continue
        s = line.strip()
        if s.startswith("- 来源：") or s.startswith("- 来源:"):
            cur["source"] = s.split("：", 1)[-1].split(":", 1)[-1].strip()
        if s.startswith("- 标签：") or s.startswith("- 标签:"):
            cur["tags"] = [t.strip() for t in TAG_RE.findall(s) if t.strip()]
        for flag in ("待核", "慎用", "自报"):
            if f"[{flag}]" in s or f"\"{flag}\"" in s or f"“{flag}”" in s:
                if flag not in cur["flags"]:
                    cur["flags"].append(flag)
    if cur:
        entries.append(cur)
    return entries


def build_index(vault_dir: Path) -> str:
    all_entries = []
    stats_rows = []
    by_tag: dict[str, list[dict]] = defaultdict(list)
    flagged = []

    for prefix, label, fname in MATERIAL_FILES:
        items = parse_file(vault_dir / fname)
        max_num = max((x["num"] for x in items), default=0)
        stats_rows.append(f"| {prefix} | {label} | `{fname}` | {len(items)} | `{prefix}-{max_num:03d}` |" if max_num else f"| {prefix} | {label} | `{fname}` | 0 | - |")
        for it in items:
            it["type"] = label
            all_entries.append(it)
            for tag in it["tags"] or ["未分类"]:
                by_tag[tag].append(it)
            if any(f in ("待核", "慎用") for f in it["flags"]):
                flagged.append(it)

    sources_path = vault_dir / "sources.md"
    source_count = 0
    if sources_path.exists():
        source_count = sum(1 for l in sources_path.read_text(encoding="utf-8").splitlines() if l.strip().startswith("| SRC-"))

    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    lines = [
        "# 第二大脑 · 语料库总索引",
        "",
        f"> 自动生成于 {now}｜已登记来源：{source_count} 场｜累计素材：{len(all_entries)} 条",
        "",
        "## 一、分类统计",
        "",
        "| 编号前缀 | 类别 | 文件 | 条数 | 最新编号 |",
        "|---|---|---|---|---|",
        *stats_rows,
        "",
        "## 二、按标签速查",
        "",
    ]

    if not by_tag:
        lines.append("_暂无素材，完成第一场逐字稿蒸馏后重新运行本脚本即可生成。_")
    else:
        for tag, items in sorted(by_tag.items(), key=lambda kv: (-len(kv[1]), kv[0])):
            lines.append(f"### [{tag}]（{len(items)} 条）")
            lines.append("")
            for it in items:
                src = f" — {it['source']}" if it["source"] else ""
                fl = f" `{' / '.join(it['flags'])}`" if it["flags"] else ""
                lines.append(f"- **{it['code']}**（{it['type']}）：{it['title']}{src}{fl}")
            lines.append("")

    if flagged:
        lines.extend([
            "## 三、人工复核清单（待核 / 慎用）",
            "",
        ])
        for it in flagged:
            lines.append(f"- **{it['code']}** `{' / '.join(it['flags'])}`：{it['title']}")
        lines.append("")

    return "\n".join(lines)


def main() -> None:
    if len(sys.argv) > 1:
        vault_dir = Path(sys.argv[1]).expanduser().resolve()
    else:
        vault_dir = Path.cwd() / "vault"
    vault_dir.mkdir(parents=True, exist_ok=True)
    out = vault_dir / "index.md"
    out.write_text(build_index(vault_dir), encoding="utf-8")
    print(f"已生成索引：{out}")


if __name__ == "__main__":
    main()
