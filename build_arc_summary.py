#!/usr/bin/env python3
"""
Build a condensed arc summary for full-novel evaluation.
For each chapter: opening passage, closing passage, plus key dialogue.
Gives the reader panel enough to evaluate the ARC without sending the full novel.
"""
import re
import sys
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).parent
load_dotenv(BASE_DIR / ".env")

CHAPTERS_DIR = BASE_DIR / "chapters"

OPENING_CJK_CHARS = 200
CLOSING_CJK_CHARS = 200
OPENING_WORDS = 150
CLOSING_WORDS = 150


def _is_cjk_dominant(text):
    cjk = sum(1 for c in text if '\u4e00' <= c <= '\u9fff')
    return cjk > 50 and cjk > len(text) * 0.2


def _word_or_char_count(text):
    if _is_cjk_dominant(text):
        return sum(1 for c in text if '\u4e00' <= c <= '\u9fff')
    return len(text.split())


def call_writer(prompt, max_tokens=4000):
    sys.path.insert(0, str(BASE_DIR))
    from llm import call_writer as _llm_call_writer
    return _llm_call_writer(
        prompt,
        system=(
            "你精确地总结小说章节。说清：发生了什么、改变了什么、留下了什么悬而未决的问题。"
            "不评价。不夸赞。只记事件和位移。用中文回答。"
        ),
        max_tokens=max_tokens,
    )


def extract_key_passages(text):
    """Get opening, closing, and key dialogue from a chapter."""
    if _is_cjk_dominant(text):
        # Strip code-fence and headings noise; index by characters
        chars = text.strip()
        opening = chars[:OPENING_CJK_CHARS]
        closing = chars[-CLOSING_CJK_CHARS:]
    else:
        words = text.split()
        opening = ' '.join(words[:OPENING_WORDS])
        closing = ' '.join(words[-CLOSING_WORDS:])

    # Extract dialogue: Chinese 「」『』"" and Western quotes
    patterns = [
        r'「([^」]{8,})」',
        r'『([^』]{8,})』',
        r'"([^"]{8,})"',
        r'"([^"]{20,})"',
    ]
    dialogue = []
    for p in patterns:
        dialogue.extend(re.findall(p, text))
    dialogue = sorted(set(dialogue), key=len, reverse=True)
    top_dialogue = dialogue[:3]

    return opening, closing, top_dialogue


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


def get_premise():
    """Try to extract a premise from outline.md / canon.md / MYSTERY.md."""
    for fname in ("outline.md", "canon.md", "MYSTERY.md"):
        p = BASE_DIR / fname
        if not p.exists():
            continue
        text = p.read_text()
        # Strip HTML comments
        text = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)
        # Look for explicit premise sections
        for header in ("故事前提", "前提", "Premise", "PREMISE", "故事概念"):
            m = re.search(
                rf"(?:^|\n)#+\s*{re.escape(header)}\s*[:：]?\s*\n+(.+?)(?=\n#+\s|\Z)",
                text, re.DOTALL,
            )
            if m:
                premise = m.group(1).strip()
                if premise:
                    return premise[:1500]
    return ""


def chapter_files():
    files = sorted(CHAPTERS_DIR.glob("ch_*.md"))
    out = []
    for p in files:
        m = re.match(r"ch_(\d+)\.md", p.name)
        if m:
            out.append((int(m.group(1)), p))
    return out


def main():
    summaries = []
    chapters = chapter_files()
    if not chapters:
        print("错误: 未找到任何章节", file=sys.stderr)
        sys.exit(1)

    total_wc = 0

    for ch, path in chapters:
        text = path.read_text()
        wc = _word_or_char_count(text)
        total_wc += wc
        opening, closing, dialogue = extract_key_passages(text)

        summary = call_writer(
            f"用恰好三句话概括这一章。发生了什么，改变了什么，留下什么悬而未决的问题。\n\n"
            f"第 {ch} 章：\n{text}",
            max_tokens=300,
        )

        entry = f"""### 第 {ch} 章 ({wc} 字)
**摘要：** {summary}

**开头：** {opening}……

**结尾：** ……{closing}

**关键对白：**
"""
        for d in dialogue:
            entry += f'> 「{d}」\n\n'

        summaries.append(entry)
        print(f"第 {ch} 章: 已概括 ({wc} 字)")

    title = get_title()
    premise = get_premise()

    full_parts = [
        f"# 《{title}》",
        "## 全弧概要（供读者评议团使用）",
        "",
        f"本文档包含每一章的摘要、开头与结尾段落、关键对白。"
        f"全书共 {len(chapters)} 章，约 {total_wc:,} 字。",
        "",
    ]
    if premise:
        full_parts += ["故事前提：", "", premise, ""]
    full_parts += ["---", ""]

    full = "\n".join(full_parts) + "\n---\n\n".join(summaries)

    out_path = BASE_DIR / "arc_summary.md"
    out_path.write_text(full)
    print(f"\n保存至 {out_path} ({_word_or_char_count(full)} 字)")


if __name__ == "__main__":
    main()
