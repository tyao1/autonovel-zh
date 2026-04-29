#!/usr/bin/env python3
"""
One-shot characters.md generator for foundation phase.
Reads seed.txt + voice.md + world.md + CRAFT.md, calls writer model.
"""
import sys
from pathlib import Path

BASE_DIR = Path(__file__).parent
sys.path.insert(0, str(BASE_DIR))
from llm import call_writer as _call_writer

CHAR_SYSTEM = (
    "你是中文小说的人物设计师，深谙 Wound/Want/Need/Lie 框架、"
    "Sanderson 三个滑块（主动性/可爱度/能力），以及对话区分度的八个维度。"
    "你创造的人物像真人——有矛盾、有秘密、有听得见的说话方式（可能是方言或行业语）。"
    "你考虑中国语境下人物的特殊困境：集体压力 vs 个人欲望、沉默作为人物特征、"
    "面子的双重性、代际位置带来的约束。"
    "你绝不用 AI 中文味道：不写'眼神复杂/眼底深处/心如刀绞/不禁/仿佛/微微'，"
    "不堆砌成语，不用'墨黑长发倾泻而下/深邃眼眸'之类套语外貌。"
    "你写干净、直接的散文。"
)


def call_writer(prompt, max_tokens=16000):
    return _call_writer(prompt, system=CHAR_SYSTEM, max_tokens=max_tokens)

seed = (BASE_DIR / "seed.txt").read_text()
world = (BASE_DIR / "world.md").read_text()

# Voice Part 2 only
voice = (BASE_DIR / "voice.md").read_text()
voice_lines = voice.split('\n')
part2_start = next(i for i, l in enumerate(voice_lines) if 'Part 2' in l or '第二部分' in l)
voice_part2 = '\n'.join(voice_lines[part2_start:])

prompt = f"""为这部中文长篇小说构建一份完整的"人物档案"（characters.md）。
这份文件是关于：**这个故事里有谁、什么驱动他们、他们怎么说话、他们在藏什么**——
的最终参考。

种子概念：
{seed}

世界设定（人物所处的世界）：
{world}

声音身份（小说的调性）：
{voice_part2}

人物技艺要求（参考 CRAFT.md）：

### 三个滑块（Sanderson）
每个人物有三个独立维度（0-10）：
  主动性（PROACTIVITY）—— TA 推动情节还是被情节推着走？
  可亲近度（LIKABILITY）—— 读者是否会共情？
  能力值（COMPETENCE）—— TA 在自己的领域里有多行？
规则：有戏的人物 = 至少两个维度高，或一个高且有清晰成长。

### Wound / Want / Need / Lie 框架
一条因果链：
  幽灵（前史事件）→ 伤口（持续的损伤）→ 谎言（用来应对的错误信念）
    → 想要（由谎言驱动的外部目标）→ 需要（与谎言对立的内在真相）
规则：Want 和 Need 必须**对立**。Lie 一句话能说清。Need 是它的直接反面。

### 对话的区分度（8 个维度）
1. 词汇等级（书面 vs 口语 vs 方言 vs 行业语）
2. 句子长度
3. 缩略 / 正式程度
4. 口头禅
5. 提问 vs 陈述的比例
6. 打断 / 接话方式
7. 比喻领域（TA 拿什么类比什么）
8. 直接 vs 拐弯抹角

测试：删掉所有"XX 说"，能否仅凭对话辨认出谁在说话？

### 中国语境下的特殊维度
- **代际位置**：在家中是老大／老幺／中间？为父母提供什么？欠父母什么？
- **集体压力 vs 个人欲望**：单位／家族／同辈／网络对 TA 的期待；
  TA 真正想要的是什么？这两者的差距决定了 TA 的张力。
- **面子的双重性**：TA 在公开场合维持的是什么形象？
  TA 私下崩溃时是什么样？
- **沉默的内容**：TA 永远不开口说的是什么？为什么？
- **方言／行业语**：TA 的语言里能不能听出地域、阶层、行业？

构建至少包含下列层次的人物：

1. **主人公（POV 视角）**
   - 完整的 Ghost / Wound / Want / Need / Lie 链
   - 三个滑块（带理由）
   - 弧线类型（正向／负向／平稳）
   - 详细的语言模式（8 个维度，带例句）
   - 身体习惯和无意识的小动作
   - 至少 2 个秘密
   - 主要关系图谱
   - 中国语境下的特殊维度（代际位置、面子的双重性、沉默的内容）

2. **核心对手 / 制造冲突的人物**
   - 不是反派——是利益与主人公冲突的人
   - TA 自己的 Wound/Want/Need/Lie（必须是可理解的，不是坏人）

3. **家族关系网**（父／母／兄弟姐妹／配偶 / 子女中至少 2-3 人）
   - 即使在故事大部分时间里"不在场"也要写厚
   - 他们对主人公**意味着什么**：恩、债、阴影、镜子、参照

4. **结构性／制度性人物**（领导、单位、警察、医生、老师、村干部等）
   - 体现"系统"的人——不是坏，是位置决定立场
   - TA 自以为在保护谁／维护什么

5. **同辈／朋友／同事**（至少 1-2 人）
   - 主人公的对照面：另一种活法
   - 在关键时刻能选择帮或不帮主人公

每个人物都要包含：
- 姓名、年龄、职业、籍贯（如果重要）
- Ghost / Wound / Want / Need / Lie 链（主要人物）
- 三个滑块（数值 + 理由）
- 弧线类型与轨迹
- 语言模式（8 个维度，带 1-2 句例句）
- **外貌**：避免"清瘦／英俊／清丽"。给一两个**具体的、奇怪的**特征
  （疤、斜视、不对称的眉毛、走路姿势、烟黄的指甲、某个无法克制的小动作）
- 身体习惯和无意识的小动作
- 秘密（读者不会立即知道的）
- 主要关系（与其他人物的张力点）
- 主题角色（这个人物体现的是哪个问题？）

重要：
- 人物之间要**互联**。他们的"想要"必须互相冲突。
- 每个秘密如果被揭开都会**改变故事走向**——否则那不是秘密，是装饰。
- 语言模式要**不同到能通过"删掉对话标签也能辨认"测试**。
- 主要对手要写得和主人公**一样厚**——不能是工具人。
- 禁用 AI 中文味道：不写"眼神复杂／眼底深处／心如刀绞／不禁／仿佛／微微"，
  不堆砌成语，不用"墨黑长发倾泻而下／深邃眼眸"之类套语外貌。
  也不要"举手投足间散发着……的气质"。
- 干净直接的散文。
- 目标 3000-4000 字。密实的人物刻画，不灌水。
"""

print("Calling writer model...", file=sys.stderr)
result = call_writer(prompt)
out = BASE_DIR / "characters.md"
out.write_text(result)
print(f"Wrote {out} ({len(result)} chars)", file=sys.stderr)
