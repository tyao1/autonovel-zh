#!/usr/bin/env python3
"""
Draft a single chapter using the writer model.
Usage: python draft_chapter.py 1
"""
import re
import sys
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).parent
load_dotenv(BASE_DIR / ".env")

CHAPTERS_DIR = BASE_DIR / "chapters"


def call_writer(prompt, max_tokens=16000):
    sys.path.insert(0, str(BASE_DIR))
    from llm import call_writer as _llm_call_writer
    return _llm_call_writer(
        prompt,
        system=(
            "你是中文当代长篇小说的作家，正在写这一章。"
            "第三人称限制视角，过去时，锁定一个 POV 人物。"
            "严格遵守 voice.md 的声音定义。打到提纲里每一个节拍。"
            "不写禁用词。不要直接说情绪——通过具体动作和感官细节展现。"
            "你的散文具体、感官化、有质感。比喻来自人物的经验。"
            "句子长短交错。信任读者。"
            "写**完整**的一章——不要截断、不要总结、不要跳过。"
        ),
        max_tokens=max_tokens,
    )


def load_file(path):
    try:
        return Path(path).read_text()
    except FileNotFoundError:
        return ""


def extract_chapter_outline(outline_text, chapter_num):
    """Extract a specific chapter's outline entry. Matches both English (Ch N) and Chinese (第 N 章) headings."""
    pattern = (
        rf'###\s*(?:Ch\s*{chapter_num}[:：]|第\s*{chapter_num}\s*章[:：]?)'
        rf'.*?(?=###\s*(?:Ch\s*{chapter_num + 1}[:：]|第\s*{chapter_num + 1}\s*章[:：]?)'
        rf'|##\s*Foreshadowing|##\s*伏笔|$)'
    )
    match = re.search(pattern, outline_text, re.DOTALL)
    return match.group(0).strip() if match else "(not found)"


def extract_next_chapter_outline(outline_text, chapter_num):
    """Extract the next chapter's outline (just first few lines for continuity)."""
    next_entry = extract_chapter_outline(outline_text, chapter_num + 1)
    if next_entry == "(not found)":
        return "(final chapter)"
    lines = next_entry.split('\n')[:10]
    return '\n'.join(lines)


def main():
    chapter_num = int(sys.argv[1])

    # Load all context
    voice = load_file(BASE_DIR / "voice.md")
    world = load_file(BASE_DIR / "world.md")
    characters = load_file(BASE_DIR / "characters.md")
    outline = load_file(BASE_DIR / "outline.md")
    canon = load_file(BASE_DIR / "canon.md")  # noqa: F841

    # Chapter-specific context
    chapter_outline = extract_chapter_outline(outline, chapter_num)
    next_chapter = extract_next_chapter_outline(outline, chapter_num)

    # Previous chapter (if exists)
    prev_path = CHAPTERS_DIR / f"ch_{chapter_num - 1:02d}.md"
    if prev_path.exists():
        prev_text = prev_path.read_text()
        prev_tail = prev_text[-2000:] if len(prev_text) > 2000 else prev_text
    else:
        prev_tail = "（这是第一章——没有上一章）"

    prompt = f"""写本书的第 {chapter_num} 章。

声音定义（必须严格遵守）：
{voice}

本章提纲（每一拍都要打到）：
{chapter_outline}

下一章提纲（用于连续性——本章结尾要能流入下一章）：
{next_chapter}

上一章结尾（从这里继续）：
{prev_tail}

世界设定（背景与质感的参考）：
{world}

人物档案（说话方式与行为的参考）：
{characters}

写作指令：
1. 写**完整**的一章。目标 4500-6500 字（中文字符）。不要截断、不要总结。
2. 第三人称限制视角，过去时，锁定一个 POV 人物（按提纲）。
3. 按顺序打到提纲里所有编号节拍。
4. 把"伏笔/Plants"列出的全部线都埋下去。
5. 给出感官细节：人物听到什么、闻到什么、身体的反应。
6. 对白遵循 characters.md 里的说话方式。
7. 不用 voice.md Part 1 列出的禁用词。
8. 不写 AI 套路：不要"心中涌起一阵"、"莫名地"、"五味杂陈"、
   "一种说不出的感觉"、"嘴角勾起一抹"、"眼神复杂"、"空气凝固"、
   "心跳漏了一拍"、"深深吸了一口气"。
9. 句长交替。短句给冲击，长句给知觉。
10. 比喻必须来自 POV 人物的具体经验（行业、身体、童年、城市）。
11. 信任读者。不要解释场景的含义，让它自己落地。
12. 开头从场景进，不要从概述/解释进。结尾落在一个具体的瞬间，
    不是总结。

要避开的模式（前几章都被标过）：
13. 不要三件套感官罗列。绝不"X。Y。Z。"或"X 和 Y 和 Z"作为
    并列三项。合并两个、删一个、或者重排结构。
14. 一章里"他/她没有 X"不超过一次。改成主动表达或直接删掉。
15. 不要"他/她想到 X"。换成：思想本身作为残句、一个具体动作、
    或对白。
16. 一章里"像 X 做 Y 那样"作为比喻连接超过两次 → 换结构或删掉。
17. 演了之后不再告知。如果一场戏已经把事情演出来了，不要让
    叙述者再复述一次。信任场景。
18. 不要把分隔符（---）当节奏拐杖。只在真正的时间/地点跳跃时
    使用。一章最多 2 处。
19. 段落长度要刻意变化。同一长度的段落不要连续 3 段以上。
    至少包含一个 1-2 句的段落和一个 6+ 句的段落。
20. 本章结尾必须不同于此前章节的结尾。找属于**这一章**的结尾。
21. 至少包含一个"出乎意料"的瞬间——人物说错话、情绪节拍提前
    或推迟到达、一个不符合预期模式的细节。可预测的精彩仍是
    可预测。
22. 偏向场景而非概述。至少 70% 篇幅"在场"（一刻一刻、有动作
    有对白），而不是"概述"（叙述者压缩时间）。
23. 对白像说话不像书面语。人物偶尔会结巴、打断、欲言又止、
    说错一点什么。一个 14 岁的孩子不说精雕的格言。

现在开始写。完整正文，从头到尾。
"""

    print(f"Drafting Chapter {chapter_num}...", file=sys.stderr)
    result = call_writer(prompt)

    # Save
    out_path = CHAPTERS_DIR / f"ch_{chapter_num:02d}.md"
    out_path.write_text(result)
    print(f"Saved to {out_path}", file=sys.stderr)
    char_count = sum(1 for c in result if '\u4e00' <= c <= '\u9fff')
    print(f"Char count: {char_count} CJK chars", file=sys.stderr)


if __name__ == "__main__":
    main()
