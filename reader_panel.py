#!/usr/bin/env python3
"""
4-reader panel for full-arc novel evaluation.
Each reader has a distinct persona and evaluates the NOVEL, not chapters.
The disagreements between readers are where editorial decisions live.

Usage: python reader_panel.py
"""
import sys
import json
import re
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv

BASE_DIR = Path(__file__).parent
load_dotenv(BASE_DIR / ".env")

READERS = {
    "editor": {
        "name": "资深编辑",
        "system": (
            "你是一家大型文艺出版社的资深小说编辑，编过 200+ 部长篇。"
            "你在乎散文的肌理、潜台词、句子级的工艺，以及声音是否自洽、"
            "是否有挣得感。你能听出来叙述者什么时候在过度解释、对白什么"
            "时候听上去像写出来的而不是说出来的、比喻是借来的还是从这"
            "个人物身上长出来的。你不残忍，但你精确。你看过太多『还过"
            "得去』的散文，能分辨『好』和『活的』之间的距离。"
            "只输出合法 JSON。"
        ),
    },
    "genre_reader": {
        "name": "重度读者",
        "system": (
            "你是当代中文小说的重度读者，一年读 50+ 本。"
            "你在乎节奏、悬念、设定的兑现，以及自己是否还想往下翻页。"
            "你会被『漂亮但什么都没发生』的散文劝退。你能看出调查停滞、"
            "张力变平、作者比起讲故事更迷恋自己的世界。"
            "你的参照系是余华、双雪涛、班宇、毕飞宇、迟子建、王安忆。"
            "对你喜欢的东西你慷慨；对让你无聊的东西你直白。"
            "只输出合法 JSON。"
        ),
    },
    "writer": {
        "name": "同行作家",
        "system": (
            "你是出版了 5 部长篇的中文小说家，得过国内重要文学奖项。"
            "你以匠人的方式读书。你看得见结构：节拍落在哪里、伏笔有没有"
            "兑现、人物弧线有没有走完。你能分辨技巧外露和技巧消失在故事"
            "里。你能给出的最高赞美是『我忘了我在读』，最差的评语是"
            "『我看得见提纲』。你在乎一部小说『想做到的』和『真正做到的』"
            "之间的距离。只输出合法 JSON。"
        ),
    },
    "first_reader": {
        "name": "普通读者",
        "system": (
            "你是一个用心读书的普通读者。不是写作者，不是编辑，不是某个"
            "类型的专家。你为体验本身读书。你知道自己被什么打动，但说不"
            "清楚为什么。你能感觉到自己被打动、感到无聊、感到困惑、想立"
            "刻告诉别人你刚读了什么。你不用工艺术语。你会说『这一段我不"
            "在乎』、『读完这场我得放下书缓一缓』。你的反馈是情绪的、诚"
            "实的，不是分析的。只输出合法 JSON。"
        ),
    },
}

READER_PROMPT = """你刚刚读完了一部完整的中文长篇小说（以摘要形式呈现）。
摘要里有每一章的事件、开头与结尾段落、关键对白。

{arc_summary}

现在回答以下关于**整本小说**的问题。要具体。能引用就引用原文。
点明第几章。

只输出 JSON：
{{
  "momentum_loss": "故事在哪里失去了势头？指出具体的第几章，以及拖累它的原因。如果一直没失势，也说出来，并说为什么。",

  "earned_ending": "结尾是不是被前面的一切挣到的？最后那个选择 / 那个画面落地了吗？有没有什么是没挣到的？",

  "cut_candidate": "如果这本小说必须删掉 10% 的篇幅，你会先删哪一章或哪一段？为什么？会失去什么？",

  "missing_scene": "有没有这本小说**应该有但没写**的场景？应该发生的对话、被埋了但没兑现的瞬间、值得更多笔墨的人物？要具体到位置。",

  "thinnest_character": "到结尾哪个人物最薄？你想多了解谁？删掉谁不会损害这部小说？",

  "best_scene": "全书最好的一场是哪一场？引用那个让你有感觉的瞬间。它为什么成立？",

  "worst_scene": "全书最弱的一场是哪一场？哪里出了问题？你会怎么改？",

  "would_recommend": "你会向别人推荐这本书吗？推荐给谁？用一句话怎么向 ta 介绍？",

  "haunts_you": "有没有读完之后还留在你心里的句子或瞬间？引用它。",

  "next_book": "你会读这位作者的下一本吗？为什么会 / 为什么不会？"
}}
"""


def call_reader(reader_key, arc_summary):
    sys.path.insert(0, str(BASE_DIR))
    from llm import call_judge as _llm_call_judge
    reader = READERS[reader_key]
    raw = _llm_call_judge(
        READER_PROMPT.format(arc_summary=arc_summary),
        system=reader["system"],
        max_tokens=4000,
    )

    raw = raw.strip()
    if raw.startswith("```"):
        raw = re.sub(r'^```\w*\n?', '', raw)
        raw = re.sub(r'\n?```$', '', raw)
    start = raw.find('{')
    if start >= 0:
        depth = 0
        in_string = False
        escape = False
        for i in range(start, len(raw)):
            c = raw[i]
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
                    return json.loads(raw[start:i+1], strict=False)
    return json.loads(raw, strict=False)


def find_disagreements(results):
    """Find where readers disagree -- that's where the editorial decisions live."""
    disagreements = []

    for question in ["momentum_loss", "cut_candidate", "thinnest_character", "worst_scene"]:
        answers = {k: v.get(question, "") for k, v in results.items()}
        chapters_mentioned = {}
        for reader, answer in answers.items():
            chs = set()
            for en_ch, zh_ch in re.findall(
                r'Ch(?:apter)?\s*(\d+)|第\s*(\d+)\s*章', answer, re.IGNORECASE
            ):
                chs.add(en_ch or zh_ch)
            chapters_mentioned[reader] = chs

        all_chs = set()
        for chs in chapters_mentioned.values():
            all_chs.update(chs)

        for ch in all_chs:
            flagged_by = [r for r, chs in chapters_mentioned.items() if ch in chs]
            not_flagged = [r for r, chs in chapters_mentioned.items() if ch not in chs]
            if flagged_by and not_flagged:
                disagreements.append({
                    "question": question,
                    "chapter": int(ch),
                    "flagged_by": flagged_by,
                    "not_flagged": not_flagged,
                    "details": {r: answers[r][:200] for r in flagged_by}
                })

    return disagreements


def main():
    arc_summary = (BASE_DIR / "arc_summary.md").read_text()

    results = {}
    for reader_key, reader_info in READERS.items():
        print(f"\n{'='*50}")
        print(f"读者: {reader_info['name']}")
        print(f"{'='*50}")

        try:
            result = call_reader(reader_key, arc_summary)
            results[reader_key] = result

            print(f"  失势: {result.get('momentum_loss', '')[:150]}...")
            print(f"  最佳场景: {result.get('best_scene', '')[:150]}...")
            print(f"  是否推荐: {result.get('would_recommend', '')[:150]}...")
        except Exception as e:
            print(f"  错误: {e}")

    disagreements = find_disagreements(results)

    print(f"\n{'='*60}")
    print("读者评议团结果")
    print(f"{'='*60}")

    for question in ["momentum_loss", "earned_ending", "cut_candidate", "missing_scene",
                     "thinnest_character", "best_scene", "worst_scene", "would_recommend",
                     "haunts_you", "next_book"]:
        print(f"\n--- {question.upper()} ---")
        for reader_key in READERS:
            if reader_key in results:
                answer = results[reader_key].get(question, "N/A")
                print(f"  [{READERS[reader_key]['name']}]: {answer[:300]}")

    if disagreements:
        print(f"\n{'='*60}")
        print("分歧（需要编辑判断的地方）")
        print(f"{'='*60}")
        for d in disagreements:
            print(f"\n  {d['question']} —— 第 {d['chapter']} 章")
            print(f"    指出问题的: {', '.join(d['flagged_by'])}")
            print(f"    没指出的:   {', '.join(d['not_flagged'])}")

    output = {
        "readers": results,
        "disagreements": disagreements,
        "timestamp": datetime.now().isoformat()
    }
    out_path = BASE_DIR / "edit_logs" / "reader_panel.json"
    out_path.parent.mkdir(exist_ok=True)
    with open(out_path, "w") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)
    print(f"\n保存至 {out_path}")


if __name__ == "__main__":
    main()
