#!/usr/bin/env python3
"""Generate remaining chapters + foreshadowing ledger."""
import re
import sys
from pathlib import Path

BASE_DIR = Path(__file__).parent
sys.path.insert(0, str(BASE_DIR))
from llm import call_writer as _call_writer

OUTLINE2_SYSTEM = (
    "你是中文小说架构师，正在续写一份已经开始的提纲。严格保持和前面章节相同的格式。"
    "每章必须包含：POV（叙述视角）、地点、Save the Cat 节拍位置、% 进度、"
    "情绪弧光、try-fail 类型、关键节拍、要埋的线索（plants）、要回报的（payoffs）、"
    "人物状态变化、人物在这一章相信的'谎言'、目标字数。"
    "禁用 AI 中文味道。"
)


def call_writer(prompt, max_tokens=16000):
    return _call_writer(prompt, system=OUTLINE2_SYSTEM, max_tokens=max_tokens)

part1 = (BASE_DIR / "outline.md").read_text()
mystery = (BASE_DIR / "MYSTERY.md").read_text()
mystery = re.sub(r"<!--.*?-->", "", mystery, flags=re.DOTALL).strip()

prompt = f"""下面是这部中文长篇小说提纲的已完成部分（提纲被中途截断）。
请从被截断的章节继续，补完该章，然后写完后续章节直到结尾，
最后写一份**伏笔账本**（Foreshadowing Ledger）。

已完成提纲：
{part1}

核心秘密（参考）：
{mystery}

需要补全的结构：

- 补完被截断的那一章
- 黑夜（Dark Night of the Soul）：主人公消化所学到的真相
- 破入第三幕（Break Into Three）：新信息／新视角让一切**重新组织**
- 汇集力量与制定方案（一到两章）
- 高潮章：主人公做出**那个**选择，用前文已经建立的元素完成
- 余响章：结果浮现，代价显现，关系发生不可逆改变
- 终章（Final Image）：镜照开篇意象，但显示出**变化**

每章必须包含：视角、地点、节拍位置、% 进度、情绪弧光、try-fail 类型、
关键场景节拍、埋下、回报、人物位移、本章 Lie 的状态、目标字数。

然后写一张：

## 伏笔账本

| # | 线索 | 埋下（章） | 强化（章） | 回收（章） | 类型 |
|---|------|----------|-----------|-----------|------|

至少 15 条。类型：物件 / 对白 / 动作 / 象征 / 结构。
埋下到回收距离至少 3 章。

记住：
- 高潮必须用**前文已经建立的元素**完成（不能突然冒出新人物／新道具）
- **稳定性陷阱**：不是所有东西都干净地解决；有的代价付了就付了
- 主人公的 Lie 必须在高潮中被**彻底击碎**
- 终章意象要镜照开篇，但要**显示出位移**——不是回到原点
- 后半段至少要有一章"安静"的章节
- 禁用 AI 中文味道：每个节拍写**具体的人物动作**和**具体的事件**，
  不写"主人公幡然醒悟""命运的齿轮终于停下"这种套话
"""

print("Calling writer model...", file=sys.stderr)
result = call_writer(prompt)
out = BASE_DIR / "outline.md"
existing = out.read_text()
out.write_text(existing.rstrip() + "\n\n" + result + "\n")
print(f"Appended to {out} ({len(result)} chars)", file=sys.stderr)
