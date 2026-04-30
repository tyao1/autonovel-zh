#!/usr/bin/env python3
"""
Rebuild outline.md from the actual chapters.
Reads each chapter, calls the LLM for a structured summary,
and assembles into an outline that reflects the novel as-written.
"""
import sys
import json
import re
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv

BASE_DIR = Path(__file__).parent
load_dotenv(BASE_DIR / ".env")

CHAPTERS_DIR = BASE_DIR / "chapters"


def _is_cjk_dominant(text):
    cjk = sum(1 for c in text if '\u4e00' <= c <= '\u9fff')
    return cjk > 50 and cjk > len(text) * 0.2


def _word_or_char_count(text):
    if _is_cjk_dominant(text):
        return sum(1 for c in text if '\u4e00' <= c <= '\u9fff')
    return len(text.split())


def call_model(prompt, max_tokens=1500):
    sys.path.insert(0, str(BASE_DIR))
    from llm import call_judge as _llm_call_judge
    text = _llm_call_judge(
        prompt,
        system=(
            "你为中文小说章节生成结构化的提纲条目。"
            "精确说明：发生了什么、改变了什么、埋下/回收了哪些线。"
            "只输出合法 JSON。所有字段值都用中文。"
        ),
        max_tokens=max_tokens,
    )
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r'^```\w*\n?', '', text)
        text = re.sub(r'\n?```$', '', text)
    # Take first balanced JSON object
    start = text.find('{')
    if start == -1:
        return json.loads(text)
    depth = 0
    in_string = False
    escape = False
    for i in range(start, len(text)):
        c = text[i]
        if escape:
            escape = False
            continue
        if c == '\\' and in_string:
            escape = True
            continue
        if c == '"' and not escape:
            in_string = not in_string
            continue
        if in_string:
            continue
        if c == '{':
            depth += 1
        elif c == '}':
            depth -= 1
            if depth == 0:
                return json.loads(text[start:i+1])
    return json.loads(text[start:])


def get_title():
    outline = BASE_DIR / "outline.md"
    if outline.exists():
        first_line = outline.read_text().split("\n")[0]
        title = first_line.lstrip("# ").strip()
        if title:
            return title
    ch1 = CHAPTERS_DIR / "ch_01.md"
    if ch1.exists():
        first_line = ch1.read_text().split("\n")[0]
        return first_line.lstrip("# ").strip()
    return "未命名"


def chapter_files():
    files = sorted(CHAPTERS_DIR.glob("ch_*.md"))
    out = []
    for p in files:
        m = re.match(r"ch_(\d+)\.md", p.name)
        if m:
            out.append((int(m.group(1)), p))
    return out


def main():
    entries = []
    chapters = chapter_files()
    if not chapters:
        print("错误: 未找到任何章节", file=sys.stderr)
        sys.exit(1)

    for ch, path in chapters:
        text = path.read_text()
        wc = _word_or_char_count(text)

        title_line = text.strip().split('\n')[0].lstrip('# ').strip()

        prompt = f"""分析以下这一章，输出一个结构化的中文提纲条目。

第 {ch} 章「{title_line}」（{wc} 字）

{text}

返回 JSON，字段：
- "title": 章节标题（字符串）
- "location": 主要场景所在地（字符串）
- "characters": 这一章出现的人物（字符串数组）
- "summary": 用 2-3 句中文概括发生了什么（字符串）
- "beats": 按顺序列出 3-5 个关键叙事节拍（字符串数组）
- "try_fail": 这一章的『试-败』循环类型，取自 "yes-but"/"no-and"/"yes-and"/"no-but"（字符串）
- "plants": 这一章**埋下**的伏笔（字符串数组）
- "harvests": 这一章**回收**的伏笔（字符串数组）
- "emotional_arc": 用一句中文描述这一章的情绪走向（字符串）
- "chapter_question": 这一章结尾留下的悬念问题（字符串）

只返回 JSON，不要任何其他文字。所有字段值都用中文。"""

        try:
            data = call_model(prompt)
        except Exception as e:
            print(f"  第 {ch} 章: 解析失败 — {e}")
            continue
        data["num"] = ch
        data["words"] = wc
        entries.append(data)
        print(f"  {ch:2d}. {title_line} ({wc} 字)")

    title = get_title()

    lines = []
    lines.append(f"# 《{title}》")
    lines.append("## 章节提纲（基于已写就的正文重构）")
    lines.append("")
    lines.append(f"**共 {len(entries)} 章，约 {sum(e['words'] for e in entries):,} 字**")
    lines.append("")
    lines.append("---")
    lines.append("")

    for e in entries:
        lines.append(f"### 第 {e['num']} 章：{e['title']}")
        lines.append(f"**{e['words']} 字** | **场景：** {e.get('location', 'N/A')}")
        lines.append(f"- **人物：** {', '.join(e.get('characters', []))}")
        lines.append(f"- **试-败循环：** {e.get('try_fail', 'N/A')}")
        lines.append(f"- **情绪弧：** {e.get('emotional_arc', 'N/A')}")
        lines.append("")
        lines.append(f"**摘要：** {e.get('summary', 'N/A')}")
        lines.append("")
        lines.append("**节拍：**")
        for i, b in enumerate(e.get("beats", []), 1):
            lines.append(f"{i}. {b}")
        lines.append("")
        if e.get("plants"):
            lines.append("**埋下的伏笔：**")
            for p in e["plants"]:
                lines.append(f"- {p}")
            lines.append("")
        if e.get("harvests"):
            lines.append("**回收的伏笔：**")
            for h in e["harvests"]:
                lines.append(f"- {h}")
            lines.append("")
        lines.append(f"**章末悬念：** {e.get('chapter_question', 'N/A')}")
        lines.append("")
        lines.append("---")
        lines.append("")

    lines.append("## 伏笔账本")
    lines.append("")
    lines.append("| 线索 | 埋下 | 回收 |")
    lines.append("|------|------|------|")

    all_plants = {}
    all_harvests = {}
    for e in entries:
        for p in e.get("plants", []):
            key = p[:60]
            all_plants.setdefault(key, []).append(e["num"])
        for h in e.get("harvests", []):
            key = h[:60]
            all_harvests.setdefault(key, []).append(e["num"])

    all_threads = set(list(all_plants.keys()) + list(all_harvests.keys()))
    for thread in sorted(all_threads):
        planted = ", ".join(f"第 {n} 章" for n in all_plants.get(thread, []))
        harvested = ", ".join(f"第 {n} 章" for n in all_harvests.get(thread, []))
        lines.append(f"| {thread} | {planted} | {harvested} |")

    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append(f"*基于实际章节重构于 {datetime.now().strftime('%Y-%m-%d')}。*")

    out = '\n'.join(lines)
    (BASE_DIR / "outline.md").write_text(out)
    print(f"\n已写入 outline.md ({_word_or_char_count(out)} 字)")


if __name__ == "__main__":
    main()
