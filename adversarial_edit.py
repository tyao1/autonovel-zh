#!/usr/bin/env python3
"""
Adversarial editing pass: ask the judge to CUT 500 words from each chapter.
What gets cut reveals what's weakest. The cut list IS the revision plan.

Usage: python adversarial_edit.py 1        # single chapter
       python adversarial_edit.py all      # all chapters
"""
import sys
import json
import re
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).parent
load_dotenv(BASE_DIR / ".env")

CHAPTERS_DIR = BASE_DIR / "chapters"
EDIT_LOG_DIR = BASE_DIR / "edit_logs"
EDIT_LOG_DIR.mkdir(exist_ok=True)


def _is_cjk_dominant(text):
    cjk = sum(1 for c in text if '\u4e00' <= c <= '\u9fff')
    return cjk > 50 and cjk > len(text) * 0.2


def _word_or_char_count(text):
    if _is_cjk_dominant(text):
        return sum(1 for c in text if '\u4e00' <= c <= '\u9fff')
    return len(text.split())


def call_judge(prompt, max_tokens=8000):
    sys.path.insert(0, str(BASE_DIR))
    from llm import call_judge as _llm_call_judge
    return _llm_call_judge(
        prompt,
        system=(
            "你是一个无情的文学编辑。你从散文里砍肥肉。"
            "对一句『还过得去』的句子毫无感情——只要它没在挣它的位置，就砍。"
            "你**精确引用**原文，绝不发明也不改写。"
            "始终输出合法 JSON。"
        ),
        max_tokens=max_tokens,
    )


def parse_json(text):
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r'^```\w*\n?', '', text)
        text = re.sub(r'\n?```$', '', text)
    start = text.find('{')
    if start == -1:
        start = text.find('[')
    if start == -1:
        raise ValueError("No JSON found")
    try:
        return json.loads(text[start:], strict=False)
    except json.JSONDecodeError:
        depth = 0
        in_string = False
        escape = False
        open_char = text[start]
        close_char = '}' if open_char == '{' else ']'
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
            if c == open_char:
                depth += 1
            elif c == close_char:
                depth -= 1
                if depth == 0:
                    return json.loads(text[start:i+1], strict=False)
        return json.loads(text[start:], strict=False)


EDIT_PROMPT = """你正在编辑一部中文当代写实小说的某一章。
你的任务：找出究竟该砍掉或重写哪些段落，让这一章更紧、更利、更有生气。

本章正文（共 {word_count} 字）：
{chapter_text}

你要做的事：
1. 找出 10-20 处具体的可砍 / 可重写段落。
   每一处都要：精确引用原文（**至少 12 个汉字**，引用必须从章节里
   一字不差地复制下来，不准发明、不准改写、不准翻译），说明它为什么
   弱，并归类。

2. 把每处归为以下之一：
   - FAT（赘肉）：什么都没加，删掉毫无损失
   - REDUNDANT（重复）：复述了前面已经演过 / 写过的内容
   - OVER-EXPLAIN（过度解释）：场景已经演出来了，叙述者还在替读者解释
   - GENERIC（套话）：放在任何小说里都成立，没有这本书 / 这个人物的特征
   - TELL（告知）：直接命名情绪或状态，没有用动作和感官展现
   - STRUCTURAL（结构问题）：段落 / 段落组打乱了节奏或气息

3. 对**重写**类的处理（不是简单砍掉），给出具体的中文替换文本。

4. 估计这一章总共有多少字可以砍掉而不损失任何这一章真正需要的东西。

只输出 JSON：
{{
  "cuts": [
    {{
      "quote": "从本章里精确复制的一段中文原文（至少 12 个汉字）",
      "type": "FAT|REDUNDANT|OVER-EXPLAIN|GENERIC|TELL|STRUCTURAL",
      "reason": "为什么这段该走（中文）",
      "action": "CUT 或 REWRITE",
      "rewrite": "如果 action 是 REWRITE，给出中文替换文本；如果是 CUT，写 null"
    }}
  ],
  "total_cuttable_words": N,
  "tightest_passage": "本章里最紧、最不可动的 2-3 句中文原文",
  "loosest_passage": "本章里最该改的 2-3 句中文原文",
  "overall_fat_percentage": N,
  "one_sentence_verdict": "用一句中文说出这一章的长处和拖累它的东西"
}}
"""


def edit_chapter(ch_num):
    ch_path = CHAPTERS_DIR / f"ch_{ch_num:02d}.md"
    text = ch_path.read_text()
    word_count = _word_or_char_count(text)

    prompt = EDIT_PROMPT.format(chapter_text=text, word_count=word_count)
    raw = call_judge(prompt)
    result = parse_json(raw)

    log_path = EDIT_LOG_DIR / f"ch{ch_num:02d}_cuts.json"
    with open(log_path, "w") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)

    return result, word_count


def main():
    if len(sys.argv) < 2:
        print("Usage: python adversarial_edit.py <chapter_num|all>")
        sys.exit(1)

    if sys.argv[1] == "all":
        chapter_files = sorted(CHAPTERS_DIR.glob("ch_*.md"))
        chapters = []
        for p in chapter_files:
            m = re.match(r"ch_(\d+)\.md", p.name)
            if m:
                chapters.append(int(m.group(1)))
    else:
        chapters = [int(sys.argv[1])]

    for ch in chapters:
        print(f"\n{'='*50}")
        print(f"编辑第 {ch} 章")
        print(f"{'='*50}")

        try:
            result, wc = edit_chapter(ch)
        except Exception as e:
            print(f"  错误: {e}")
            continue

        cuts = result.get("cuts", [])
        cuttable = result.get("total_cuttable_words", 0)
        fat_pct = result.get("overall_fat_percentage", 0)
        verdict = result.get("one_sentence_verdict", "")

        type_counts = {}
        for c in cuts:
            t = c.get("type", "?")
            type_counts[t] = type_counts.get(t, 0) + 1

        print(f"  字数: {wc}")
        print(f"  可砍处: {len(cuts)}")
        print(f"  可砍字数: ~{cuttable} ({fat_pct}% 赘肉)")
        print(f"  按类别: {type_counts}")
        print(f"  评语: {verdict}")
        print(f"  最紧: {result.get('tightest_passage', '')[:100]}...")
        print(f"  最松: {result.get('loosest_passage', '')[:100]}...")


if __name__ == "__main__":
    main()
