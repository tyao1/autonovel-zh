#!/usr/bin/env python3
"""
Deep manuscript review via Opus.

Sends the full novel to Claude Opus for dual-persona review:
  1. 文学评论家 (newspaper book review style)
  2. 小说工艺教授 (specific, actionable craft suggestions)

Usage:
  python review.py                    # Review, save to edit_logs/
  python review.py --output reviews.md  # Also save human-readable copy
  python review.py --parse            # Parse last review into actionable items
"""
import sys
import json
import re
import argparse
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv

BASE_DIR = Path(__file__).parent
load_dotenv(BASE_DIR / ".env", override=True)

CHAPTERS_DIR = BASE_DIR / "chapters"
LOGS_DIR = BASE_DIR / "edit_logs"


def _is_cjk_dominant(text):
    cjk = sum(1 for c in text if '\u4e00' <= c <= '\u9fff')
    return cjk > 50 and cjk > len(text) * 0.2


def _word_or_char_count(text):
    if _is_cjk_dominant(text):
        return sum(1 for c in text if '\u4e00' <= c <= '\u9fff')
    return len(text.split())


REVIEW_PROMPT = """请阅读下面这部中文长篇小说《{title}》。
**先**作为一位文学评论家写一篇评论（像报纸书评那样的笔法），
**然后**作为一位小说工艺教授再写一遍——给出具体、可执行的修订建议。
保持公允但诚实。如果你觉得没有缺陷，可以不写缺陷。

### 评分

请在评论家部分末尾给出星级评分，使用 ★ 符号（满分 5 颗，可用 ½）。

### 教授部分的格式

教授部分用编号列表：

```
1. 标题——一句话指出问题
   严重度: 主要 / 中等 / 轻微
   类型: 压缩 / 增写 / 机械问题 / 结构调整 / 修订
   具体建议:
   …详细的中文建议…

2. …
```

### 严重度词汇
- **主要**：影响整本书的根本问题
- **中等**：明显但不致命
- **轻微**：可改可不改的微调

### 类型词汇
- **压缩**：删 / 砍 / 合并 / 精简
- **增写**：补 / 加 / 引入 / 给出更多
- **机械问题**：重复 / 反复出现的小动作或词组
- **结构调整**：移动 / 重排 / 调整顺序
- **修订**：其他类型的句子级 / 段落级修改

如果你认为某项问题其实是『有意为之』、『单独看不算缺陷』，
请显式写出 **限定**：『这一项各自独立看其实是 OK 的，
只是放到一起会显得…』之类的措辞。

### 小说全文

{manuscript}"""


def call_opus(prompt, max_tokens=8000):
    """Call review model via local CLI bridge."""
    sys.path.insert(0, str(BASE_DIR))
    from llm import call_review as _llm_call_review
    print(f"发送给评论模型 ({len(prompt):,} chars)...", file=sys.stderr)
    return _llm_call_review(prompt, max_tokens=max_tokens)


def get_title():
    """Extract novel title from first chapter or outline."""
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


def build_manuscript():
    """Concatenate all chapters into a single text."""
    chapters = sorted(CHAPTERS_DIR.glob("ch_*.md"))
    if not chapters:
        print("错误: 未找到任何章节", file=sys.stderr)
        sys.exit(1)

    parts = []
    for ch in chapters:
        parts.append(ch.read_text())

    manuscript = "\n\n---\n\n".join(parts)
    wc = _word_or_char_count(manuscript)
    print(f"全稿: {len(chapters)} 章, {wc:,} 字", file=sys.stderr)
    return manuscript


# Severity / type keyword maps (Chinese first, English fallback for legacy)
SEV_MAJOR = ['主要', '严重', '根本', '关键', '最重要',
             'major', 'significant', 'primary', 'most important']
SEV_MINOR = ['轻微', '次要', '小问题', '微调', '化妆',
             'minor', 'small', 'slight', 'cosmetic']

TYPE_COMPRESSION = ['压缩', '砍', '删', '合并', '精简', '裁',
                    'cut', 'compress', 'trim', 'reduce', 'consolidate']
TYPE_ADDITION = ['增写', '增加', '补', '加', '引入', '扩写', '给出更多',
                 'add', 'expand', 'introduce', 'give', 'more']
TYPE_MECHANICAL = ['机械', '重复', '反复', '频繁', '小动作', '口头禅',
                   'repetit', 'recurring', 'frequency', 'tic', 'gesture']
TYPE_STRUCTURAL = ['结构调整', '重排', '移动', '调整顺序', '重组',
                   'restructur', 'rearrang', 'move', 'reorganiz']

QUALIFIED_PHRASES = [
    '单独看', '各自独立', '基本成立', '其实是有意', '不是缺陷',
    '只是放到一起', '相对于…的代价', '深思熟虑的选择', '主题上自洽',
    'individually fine', 'largely successful', 'each instance works',
    'minor relative to', 'small complaint', 'costs of ambition',
    'not a flaw', 'deliberate choice', 'thematically coherent'
]

PROFESSOR_SECTION_RE = re.compile(
    r'(?:小说工艺教授|工艺教授|教授部分|作为(?:一位)?(?:小说)?(?:工艺)?教授|'
    r'Professor|PROFESSOR|professor).*?'
    r'(?:评论|分析|工艺|建议|review|Review|Assessment|Analysis|Craft)',
    re.DOTALL
)


def parse_review(review_text):
    """Parse a review into structured actionable items."""
    items = []

    sections = PROFESSOR_SECTION_RE.split(review_text, maxsplit=1)
    critic_text = sections[0] if sections else review_text
    professor_text = sections[1] if len(sections) > 1 else ""

    # Extract star rating
    star_match = re.search(r'★+½?|(\d+\.?\d*)\s*/?\s*(?:out of\s*)?(?:five|5|五)', critic_text)
    stars = None
    if star_match:
        star_str = star_match.group(0)
        stars = star_str.count('★') + (0.5 if '½' in star_str else 0)

    # Extract numbered items
    prof_items = re.split(r'\n(?=\d+\.\s+\S)', professor_text)

    for section in prof_items:
        if not section.strip():
            continue

        title_match = re.match(r'(\d+)\.\s+(.+?)(?:\n|$)', section)
        if not title_match:
            continue

        num = int(title_match.group(1))
        title = title_match.group(2).strip()

        text_lower = section.lower()

        if any(w in section for w in SEV_MAJOR if not w.isascii()) or \
           any(w in text_lower for w in SEV_MAJOR if w.isascii()):
            severity = "major"
        elif any(w in section for w in SEV_MINOR if not w.isascii()) or \
             any(w in text_lower for w in SEV_MINOR if w.isascii()):
            severity = "minor"
        else:
            severity = "moderate"

        def _matches(keywords):
            return any(w in section for w in keywords if not w.isascii()) or \
                   any(w in text_lower for w in keywords if w.isascii())

        if _matches(TYPE_COMPRESSION):
            fix_type = "compression"
        elif _matches(TYPE_ADDITION):
            fix_type = "addition"
        elif _matches(TYPE_MECHANICAL):
            fix_type = "mechanical"
        elif _matches(TYPE_STRUCTURAL):
            fix_type = "structural"
        else:
            fix_type = "revision"

        qualified = any(p in section for p in QUALIFIED_PHRASES if not p.isascii()) or \
                    any(p in text_lower for p in QUALIFIED_PHRASES if p.isascii())

        suggestion = ""
        sugg_match = re.search(
            r'(?:具体建议|建议|Specific\s+[Ss]uggestion[s]?|[Ss]uggestion[s]?)\s*[:：]?\s*\n?(.*?)'
            r'(?=\n\d+\.|\n\n[A-Z]|\Z)',
            section, re.DOTALL
        )
        if sugg_match:
            suggestion = sugg_match.group(1).strip()[:500]

        items.append({
            "number": num,
            "title": title,
            "severity": severity,
            "type": fix_type,
            "qualified": qualified,
            "suggestion": suggestion,
            "full_text": section.strip()[:1000],
        })

    return {
        "stars": stars,
        "critic_summary": critic_text.strip()[:500],
        "professor_items": items,
        "total_items": len(items),
        "major_items": sum(1 for i in items if i["severity"] == "major"),
        "qualified_items": sum(1 for i in items if i["qualified"]),
        "raw_text": review_text,
    }


def should_stop(parsed_review):
    stars = parsed_review.get("stars", 0) or 0
    total = parsed_review["total_items"]
    major = parsed_review["major_items"]
    qualified = parsed_review["qualified_items"]

    if stars >= 4.5 and major == 0:
        return True, "★★★★½ 且无主要问题"
    if stars >= 4 and total > 0 and qualified / total > 0.5:
        return True, f"{int(stars)} 星，{qualified}/{total} 项被限定为非缺陷"
    if total <= 2:
        return True, f"只发现 {total} 项问题"

    return False, f"{major} 项主要问题，{total - qualified} 项未被限定"


def cmd_review(args):
    title = get_title()
    manuscript = build_manuscript()

    prompt = REVIEW_PROMPT.format(title=title, manuscript=manuscript)

    review_text = call_opus(prompt)

    LOGS_DIR.mkdir(exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_path = LOGS_DIR / f"{timestamp}_review.json"

    parsed = parse_review(review_text)
    parsed["timestamp"] = timestamp
    parsed["title"] = title
    parsed["word_count"] = _word_or_char_count(manuscript)

    log_path.write_text(json.dumps(parsed, indent=2, default=str, ensure_ascii=False))
    print(f"\n评论已保存至 {log_path}", file=sys.stderr)

    if args.output:
        Path(args.output).write_text(review_text)
        print(f"可读副本: {args.output}", file=sys.stderr)

    stop, reason = should_stop(parsed)
    print(f"\n{'='*50}")
    print("评论摘要")
    print(f"  星级: {parsed['stars']}")
    print(f"  问题: {parsed['total_items']} 项 (其中 {parsed['major_items']} 项主要)")
    print(f"  限定: {parsed['qualified_items']}/{parsed['total_items']}")
    print(f"  停止修订? {'是 — ' + reason if stop else '否 — ' + reason}")
    print(f"{'='*50}")

    return parsed


def cmd_parse(args):
    LOGS_DIR.mkdir(exist_ok=True)
    reviews = sorted(LOGS_DIR.glob("*_review.json"), reverse=True)
    if not reviews:
        print("未找到评论，先运行: review.py")
        sys.exit(1)

    latest = json.loads(reviews[0].read_text())

    print(f"最新评论: {latest.get('timestamp', 'unknown')}")
    print(f"星级: {latest.get('stars', '?')}")
    print(f"\n可执行项 ({latest['total_items']}):")

    for item in latest.get("professor_items", []):
        qual = " [限定]" if item["qualified"] else ""
        print(f"\n  {item['number']}. [{item['severity'].upper()}] [{item['type']}]{qual}")
        print(f"     {item['title']}")
        if item["suggestion"]:
            print(f"     建议: {item['suggestion'][:120]}...")

    stop, reason = should_stop(latest)
    print(f"\n{'='*50}")
    print(f"停止修订? {'是 — ' + reason if stop else '否 — ' + reason}")
    print(f"{'='*50}")


def main():
    parser = argparse.ArgumentParser(description="经 Opus 的全稿深度评审")
    parser.add_argument("--output", "-o", default=None, help="把可读评论写到指定文件")
    parser.add_argument("--parse", action="store_true", help="解析最近一次评论")

    args = parser.parse_args()

    if args.parse:
        cmd_parse(args)
    else:
        cmd_review(args)


if __name__ == "__main__":
    main()
