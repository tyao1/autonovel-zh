#!/usr/bin/env python3
"""Generate outline.md from seed + world + characters + mystery + craft."""
import re
import sys
from pathlib import Path

BASE_DIR = Path(__file__).parent
sys.path.insert(0, str(BASE_DIR))
from llm import call_writer as _call_writer

OUTLINE_SYSTEM = (
    "你是中文小说架构师，熟悉 Save the Cat 节拍、Sanderson 的承诺-推进-回报、"
    "Dan Harmon 故事圆、MICE Quotient 等结构理论。"
    "你写出的提纲让作者能直接据此动笔，不需要在草稿时临场发明结构。"
    "每章都有：节拍、情绪弧光、try-fail 类型、要埋下的线索（plants）、要回报的线索（payoffs）、"
    "人物状态变化、要遵守的'谎言'（character lie）、目标字数。"
    "你绝不用 AI 中文味道。你写干净、直接的散文。"
    "你不写'某天 X 终于明白了'式的提纲——明白什么要写出来。"
    "你的提纲是给作者用的工具，不是文学作品本身——但它本身不能含 AI 味道。"
)


def call_writer(prompt, max_tokens=16000):
    return _call_writer(prompt, system=OUTLINE_SYSTEM, max_tokens=max_tokens)

seed = (BASE_DIR / "seed.txt").read_text()
world = (BASE_DIR / "world.md").read_text()
characters = (BASE_DIR / "characters.md").read_text()
mystery = (BASE_DIR / "MYSTERY.md").read_text()
# Strip HTML scaffolding comments — they're docs for the human, not story content.
mystery = re.sub(r"<!--.*?-->", "", mystery, flags=re.DOTALL).strip()
craft = (BASE_DIR / "CRAFT.md").read_text()

# Voice Part 2 only
voice = (BASE_DIR / "voice.md").read_text()
voice_lines = voice.split('\n')
part2_start = next(i for i, l in enumerate(voice_lines) if 'Part 2' in l or '第二部分' in l)
voice_part2 = '\n'.join(voice_lines[part2_start:])

prompt = f"""为这部中文长篇小说构建一份完整的"章节提纲"（outline.md）。
目标：22-26 章，全文约 8 万字（每章 ~3000-4000 字）。

种子概念：
{seed}

核心秘密（仅作者可见——读者将逐步发现）：
{mystery}

世界设定：
{world}

人物档案：
{characters}

声音（调性和登记）：
{voice_part2}

技艺参考（要遵循的结构）：
{craft}

构建提纲：

## 一、整体结构（Act Structure）
划分四段：
- 第一幕（0-23%）：日常 + 设定 + 引信
- 第二幕上（23-50%）：进入 + 试探 + 中点反转
- 第二幕下（50-77%）：施压 + 真相浮现 + All Is Lost
- 第三幕（77-100%）：选择 + 高潮 + 余响
标出每个关键节点的百分比。

## 二、章节提纲

每章给出：
### 第 N 章：[标题]
- **视角**（第几人称、谁的视角；如有 POV 切换写明）
- **场景／地点**：具体到街区、房间
- **节拍**：在 Save the Cat / 三幕 / Promises-Progress-Payoff 中对应哪个节拍
- **% 位置**：在全书中的位置
- **情绪弧光**：起始情绪 → 结尾情绪
- **Try-fail 类型**：Yes-but / No-and / No-but / Yes-and
- **场景节拍（Beats）**：3-5 个必须发生的具体场景节拍
- **埋下（Plants）**：本章埋下的伏笔
- **回报（Payoffs）**：本章回收的伏笔
- **人物位移**：主人公（或其他人物）在本章结束时**改变了什么**——
  不写"她变得更坚强了"这种空话，写"她第一次拒绝接母亲电话"这种具体动作
- **谎言（Lie）**：本章里主人公的核心 Lie 是被**强化**还是被**挑战**？怎么发生的？
- **目标字数**：用于把握节奏

## 三、伏笔账本（Foreshadowing Ledger）

一张表格追踪每一条埋下的线：
| 线索 | 埋下（章） | 强化（章） | 回收（章） | 类型 |

至少 15 条。类型：物件 / 对白 / 动作 / 象征 / 结构。

## 四、关键剧情架构

第一幕（约 1-6 章）：建立主人公的日常世界、家庭位置、社会处境、核心欲望。
  早期埋下"事情不对劲"的信号（一个秘密、一个缺席、一个突然的电话、一个被遮住的旧事）。
  引信（Catalyst）：一个外部事件迫使主人公**第一次**正面看自己一直回避的事。

第二幕上（约 7-12 章）：调查／追问／靠近真相。
  主人公开始挖掘，遇到对手，结识盟友（也可能盟友本身有问题）。
  中点（Midpoint）：主人公得到一个**部分真相**，改变了 TA 的行动方向
  （可以是假胜利或假失败）。

第二幕下（约 13-18 章）：压力升级。
  对手反击。家族／单位／结构性力量开始挤压。
  主人公的 Lie 越来越撑不住。
  All Is Lost：主人公正面对峙某个最不想面对的人／事，知道了**完整的真相**。

第三幕（约 19-24 章）：主人公**理解了问题**。必须**选择**如何回答。
  高潮要在前文已经建立的规则／关系／物件里完成（不能突然冒出新元素）。
  收尾要展示选择的**后果**——不是"从此他们幸福地生活在一起"。

约束（重要）：
- 高潮必须用**前文已经建立的元素**完成（人物、关系、物件、场所、规则）
- 让"调查／追问"成为故事的引擎，叠加在人物成长线之上
- **稳定性陷阱**：坏事要真坏。不是所有东西都干净地解决。
  有的关系断了就断了，有的人死了就死了，有的代价付了就付了。
- 至少 3 章应该是"安静"的——人物为中心，行动量小，情感密度大
- 多样化 try-fail 类型：60% 以上应是 "yes-but" 或 "no-and"
  （单纯的成功 / 单纯的失败都让叙事疲惫）
- 伏笔账本里，埋下到回收的距离至少要有 3 章（不要"种了就拔"）
- 提纲里禁用 AI 中文味道：不写"主人公幡然醒悟""命运的齿轮开始转动"
  这种套话——每个节拍要写**具体的事件**和**具体的人物动作**
"""

print("Calling writer model...", file=sys.stderr)
result = call_writer(prompt)
out = BASE_DIR / "outline.md"
out.write_text(result)
print(f"Wrote {out} ({len(result)} chars)", file=sys.stderr)
