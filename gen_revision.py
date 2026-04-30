#!/usr/bin/env python3
"""
Revision chapter generator. Rewrites a chapter from a specific revision brief.
Usage: python gen_revision.py <chapter_num> <brief_file>
"""
import sys
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).parent
load_dotenv(BASE_DIR / ".env")


def call_writer(prompt, max_tokens=16000):
    sys.path.insert(0, str(BASE_DIR))
    from llm import call_writer as _llm_call_writer
    return _llm_call_writer(
        prompt,
        system=(
            "你正在按一份具体的修订简报重写中文小说的一章。"
            "严格按照简报。在做结构性修改的同时，**保留**原稿的声音、世界、人物。"
            "写完整的一章，不要截断、不要总结。"
        ),
        max_tokens=max_tokens,
    )


def main():
    ch_num = int(sys.argv[1])
    brief_file = sys.argv[2]

    voice = (BASE_DIR / "voice.md").read_text()
    characters = (BASE_DIR / "characters.md").read_text()
    world = (BASE_DIR / "world.md").read_text()
    brief = Path(brief_file).read_text()

    # Load adjacent chapters for continuity
    prev_path = BASE_DIR / "chapters" / f"ch_{ch_num - 1:02d}.md"
    next_path = BASE_DIR / "chapters" / f"ch_{ch_num + 1:02d}.md"
    prev_tail = prev_path.read_text()[-2000:] if prev_path.exists() else "（这是第一章）"
    next_head = next_path.read_text()[:1500] if next_path.exists() else "（这是最后一章）"

    # Load old version if exists
    old_path = BASE_DIR / "chapters" / f"ch_{ch_num:02d}.md"
    old_text = old_path.read_text() if old_path.exists() else "（暂无草稿）"

    prompt = f"""重写本书的第 {ch_num} 章。

修订简报（必须严格按此执行）：
{brief}

声音定义：
{voice}

人物档案：
{characters}

世界设定：
{world}

上一章结尾（保持连续性）：
{prev_tail}

下一章开头（本章结尾要能流入下一章）：
{next_head}

现有草稿（作为原料——保留可用的，砍掉不行的）：
{old_text}

反 AI 套路规则：
- 不用三件套感官罗列（X。Y。Z。）
- 一章里"他/她没有 X"不超过一次
- 不用"他/她想到 X"
- 一章里"像 X 做 Y 那样"不超过两次
- 叙述里不用"不是 X，是 Y"的修辞公式
- 不写中文 AI 套路：不要"心中涌起一阵"、"莫名地"、
  "五味杂陈"、"嘴角勾起一抹"、"眼神复杂"、"空气凝固"、
  "心跳漏了一拍"、"深深吸了一口气"
- 演了之后不再告知
- 分隔符（---）一章最多 2 处
- 至少包含一个真正让人意外的瞬间
- 70%+ 在场（对白和动作，不是概述）
- 对白像说话不像书面语

现在写出**完整**的修订版本。"""

    print(f"Rewriting Chapter {ch_num}...", file=sys.stderr)
    result = call_writer(prompt)

    out_path = BASE_DIR / "chapters" / f"ch_{ch_num:02d}.md"
    out_path.write_text(result)
    print(f"Saved to {out_path}", file=sys.stderr)
    char_count = sum(1 for c in result if '\u4e00' <= c <= '\u9fff')
    print(f"Char count: {char_count} CJK chars", file=sys.stderr)


if __name__ == "__main__":
    main()
