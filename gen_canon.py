#!/usr/bin/env python3
"""
Generate canon.md by extracting all hard facts from world.md + characters.md.
"""
import sys
from pathlib import Path

BASE_DIR = Path(__file__).parent
sys.path.insert(0, str(BASE_DIR))
from llm import call_writer as _call_writer

CANON_SYSTEM = (
    "你是中文小说的连续性编辑，正在从世界设定和人物设定文档里提取硬性事实。"
    "你精确、详尽、绝不发明源材料里没有的事实。"
    "每一条记录都必须能追溯到源文档里的某个具体陈述。"
    "硬性事实包括：人名、年龄、生日、地名、外貌特征、规则系统的规则、"
    "地理、亲属关系、已确立的过往事件、家族/单位/地方的成文与不成文规矩。"
    "输出要结构化、易查询。"
)


def call_writer(prompt, max_tokens=16000):
    return _call_writer(prompt, system=CANON_SYSTEM, max_tokens=max_tokens)

world = (BASE_DIR / "world.md").read_text()
characters = (BASE_DIR / "characters.md").read_text()
seed = (BASE_DIR / "seed.txt").read_text()

prompt = f"""把下面这些规划文档里的**所有硬性事实**提取成一份结构化的"准则数据库"（canon.md）。
"硬性事实" = 任何作者**不可违反**的东西：人名、年龄、日期、外貌、
规则系统的规则、地理、亲属关系、已确立的过往事件、风俗与禁忌。

源文档：

=== SEED.TXT ===
{seed}

=== WORLD.MD ===
{world}

=== CHARACTERS.MD ===
{characters}

输出格式（CANON.MD），按下列类别分组：

## 一、地理
- 具体地名、距离、物理属性、相对位置

## 二、时间线
- 有日期／年代的事件、人物年龄、时长

## 三、社会规则与制度
- 明文制度（户口／单位／学籍／医保／法律等）
- 不成文的规矩（人情／面子／家族优先级／敬酒顺序等）
- 行业规则与潜规则

## 四、人物事实
- 年龄、外貌特征（具体的）、口头禅／身体习惯、关系网
- 一条事实一行

## 五、政治／权力／机构关系
- 谁控制什么、联盟与冲突、合同／协议／债务

## 六、文化细节
- 风俗、禁忌、节日、饮食、服饰、方言用法

## 七、故事内已确立的事件
- 在故事时间起点之前**已经发生**的事
  （家族重大事件、童年事件、过去的婚丧、一次失踪、一场公共事件……）

规则：
- 一条事实一个 bullet。短、具体、可核查。
- 每条事实后用括号注明来源（world.md 或 characters.md）。
- **至少 80-120 条**。穷尽。
- 如果两份文档给出略有差异的细节，标注差异。
- **不要发明事实**。只记录明确写出的内容。
- 不要写"主人公似乎有一些复杂的情感"这种判断——准则只记**事实**。
"""

print("Calling writer model...", file=sys.stderr)
result = call_writer(prompt)
out = BASE_DIR / "canon.md"
out.write_text(result)
print(f"Wrote {out} ({len(result)} chars)", file=sys.stderr)
