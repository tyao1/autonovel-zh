#!/usr/bin/env python3
"""
evaluate.py -- Novel evaluation harness.

Usage:
  python evaluate.py --phase=foundation    # Score planning docs only
  python evaluate.py --chapter=5           # Score a single chapter
  python evaluate.py --full                # Score the entire novel

Output: structured scores to stdout + eval_logs/<timestamp>.json

This file is READ-ONLY during autonomous runs. The human edits it
to tune what "good" means. The agent treats it as a black box.
"""

import argparse
import json
import sys
import glob
import re
from datetime import datetime
from pathlib import Path

# --- Configuration ---
BASE_DIR = Path(__file__).parent

# Load .env file if present
from dotenv import load_dotenv
load_dotenv(BASE_DIR / ".env")

CHAPTERS_DIR = BASE_DIR / "chapters"
EVAL_LOG_DIR = BASE_DIR / "eval_logs"
EVAL_LOG_DIR.mkdir(exist_ok=True)


# ---- Mechanical Slop Detection (no LLM needed) ----

TIER1_BANNED = [
    "delve", "utilize", "leverage", "facilitate", "elucidate",
    "embark", "endeavor", "encompass", "multifaceted", "tapestry",
    "paradigm", "synergy", "synergize", "holistic", "catalyze",
    "catalyst", "juxtapose", "myriad", "plethora",
]

TIER2_SUSPICIOUS = [
    "robust", "comprehensive", "seamless", "seamlessly", "cutting-edge",
    "innovative", "streamline", "empower", "foster", "enhance", "elevate",
    "optimize", "pivotal", "intricate", "profound", "resonate",
    "underscore", "harness", "cultivate", "bolster", "galvanize",
    "cornerstone", "game-changer", "scalable",
]

TIER3_FILLER = [
    r"it'?s worth noting that",
    r"it'?s important to note that",
    r"^importantly,?\s",
    r"^notably,?\s",
    r"^interestingly,?\s",
    r"let'?s dive into",
    r"let'?s explore",
    r"as we can see",
    r"^furthermore,?\s",
    r"^moreover,?\s",
    r"^additionally,?\s",
    r"in today'?s .*(fast-paced|digital|modern)",
    r"at the end of the day",
    r"it goes without saying",
    r"when it comes to",
    r"one might argue that",
    r"not just .+, but",
]

TRANSITION_OPENERS = [
    "however", "furthermore", "additionally", "moreover",
    "nevertheless", "consequently", "nonetheless", "similarly",
]

# Fiction-specific AI tells (prose clichés that betray machine origin)
FICTION_AI_TELLS = [
    r"a sense of \w+",
    r"couldn'?t help but feel",
    r"the weight of \w+",
    r"the air was thick with",
    r"eyes widened",
    r"a wave of \w+ washed over",
    r"a pang of \w+",
    r"heart pounded in (?:his|her|their) chest",
    r"(?:raven|dark|golden|silver) (?:hair|tresses) (?:spilled|cascaded|tumbled|fell)",
    r"piercing (?:blue|green|gray|grey|dark) eyes",
    r"a knowing (?:smile|grin|look|glance)",
    r"(?:he|she|they) felt a (?:surge|rush|wave|pang|flicker) of",
    r"the silence (?:was|hung|stretched|grew) (?:heavy|thick|oppressive|deafening)",
    r"let out a breath (?:he|she|they) didn'?t (?:know|realize)",
    r"something (?:dark|ancient|primal|unnamed) stirred",
]

# Structural AI tics -- rhetorical formulas that betray AI composition
STRUCTURAL_AI_TICS = [
    r"(?:I'm|I am) not (?:saying|asking|suggesting) .{3,40}(?:I'm|I am) (?:saying|asking|suggesting)",  # "I'm not saying X. I'm saying Y"
    r"(?:which|that) means either .{3,40} or ",  # "which means either X, or Y"
    r"[Tt]here'?s a (?:difference|distinction)\.",  # formula capper
    r"[Tt]hose are (?:different|not the same) things\.",  # formula capper
    r"[Nn]ot (?:just|merely|simply) .{3,40}, but ",  # "not just X, but Y"
    r"[Nn]ot (?:from|by|because of) .{3,40}, but (?:from|by|because)",  # "not from X, but from Y" in narration
]

# Show-don't-tell detectors: emotion TELLING patterns
TELLING_PATTERNS = [
    r"\b(?:he|she|they|I|we|[A-Z]\w+) (?:felt|was|seemed|looked|appeared) (?:angry|sad|happy|scared|nervous|excited|jealous|guilty|anxious|lonely|desperate|furious|terrified|elated|miserable|hopeful|confused|relieved|horrified|disgusted|ashamed|proud|bitter|defeated|triumphant)\b",
    r"\b(?:angrily|sadly|happily|nervously|excitedly|desperately|furiously|anxiously|guiltily|bitterly|wearily|miserably)\b",
]

# 中文 AI 套路（华语小说常见的"机器味"短语）
CHINESE_AI_TELLS = [
    r"心中(?:涌起|泛起|升起)一(?:阵|股)\S{1,4}",
    r"(?:不由得|不禁|忍不住)(?:打了一个|打了个)寒(?:战|颤)",
    r"一种(?:难以|无法|说不出)(?:言喻|名状|形容)的\S+",
    r"空气(?:仿佛|似乎|好像)凝(?:固|结)了",
    r"时间(?:仿佛|似乎)(?:静止|凝固)",
    r"心(?:跳|脏)(?:漏|跳)了一(?:拍|下)",
    r"(?:他|她|我)(?:深深地?|轻轻地?|缓缓地?)(?:吸|呼)了一口气",
    r"(?:微微|轻轻)(?:皱|蹙)起(?:了)?眉(?:头)?",
    r"嘴角(?:勾|扬|挑)起一(?:抹|丝|缕)\S{1,4}的?(?:笑|弧度)",
    r"目光(?:深邃|幽深|复杂|意味深长)",
    r"眼(?:神|底|眸)(?:闪过|掠过)一(?:抹|丝)\S{1,4}",
]

# 中文"告知"代替"呈现"
CHINESE_TELLING = [
    r"(?:他|她|我)感到(?:非常|十分|无比|极其)?(?:愤怒|悲伤|开心|害怕|紧张|兴奋|嫉妒|内疚|焦虑|孤独|绝望|愧疚)",
    r"(?:他|她|我)的?(?:心情|情绪)(?:十分|非常|极其)?(?:沉重|低落|愉悦|激动|复杂)",
    r"心里(?:充满|满是)了?(?:愤怒|悲伤|喜悦|恐惧|怨恨|愧疚)",
]

# 中文俗套词（华语网文/通用文学常见空话）
CHINESE_BANNED = [
    "莫名地", "莫名其妙地", "鬼使神差", "如释重负",
    "百感交集", "五味杂陈", "感慨万千",
    "时光荏苒", "光阴似箭", "岁月如梭",
]


def _is_cjk_dominant(text: str) -> bool:
    cjk = sum(1 for c in text if '\u4e00' <= c <= '\u9fff')
    return cjk > len(text) / 4


def _count_chars(text: str) -> int:
    """Count meaningful characters/tokens. For CJK text .split() returns near-zero,
    so use char count (excluding whitespace) as a robust proxy."""
    return len(re.sub(r'\s+', '', text))


def slop_score(text):
    """
    Mechanical slop detection. Returns a dict with:
      - tier1_hits: list of (word, count)
      - tier2_hits: list of (word, count)
      - tier3_hits: list of (pattern, count)
      - em_dash_density: em dashes per 1000 words
      - sentence_length_cv: coefficient of variation (higher = more human)
      - transition_opener_ratio: fraction of paragraphs starting with transitions
      - slop_penalty: 0-10 deduction (0 = clean, 10 = pure slop)
    """
    cjk_mode = _is_cjk_dominant(text)
    words = text.lower().split()
    # For CJK, .split() produces almost nothing. Use char count for density math.
    word_count = (_count_chars(text) // 2) if cjk_mode else len(words)
    word_count = word_count or 1

    # Tier 1
    tier1_hits = []
    for w in TIER1_BANNED:
        c = sum(1 for token in words if token.strip(".,;:!?\"'()") == w)
        if c > 0:
            tier1_hits.append((w, c))

    # Tier 2 -- count per paragraph, flag clusters
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    tier2_hits = []
    tier2_cluster_count = 0
    for w in TIER2_SUSPICIOUS:
        c = sum(1 for token in words if token.strip(".,;:!?\"'()") == w)
        if c > 0:
            tier2_hits.append((w, c))
    for para in paragraphs:
        para_lower = para.lower()
        hits_in_para = sum(1 for w in TIER2_SUSPICIOUS if w in para_lower)
        if hits_in_para >= 3:
            tier2_cluster_count += 1

    # Tier 3
    tier3_hits = []
    for pattern in TIER3_FILLER:
        matches = re.findall(pattern, text, re.IGNORECASE | re.MULTILINE)
        if matches:
            tier3_hits.append((pattern, len(matches)))

    # Em dash density
    em_dashes = text.count("—") + text.count("--")
    em_dash_density = (em_dashes / word_count) * 1000

    # Sentence length variation (coefficient of variation)
    sentences = re.split(r'[.!?]+', text)
    sentences = [s.strip() for s in sentences if len(s.strip().split()) > 2]
    if len(sentences) > 2:
        lengths = [len(s.split()) for s in sentences]
        mean_len = sum(lengths) / len(lengths)
        variance = sum((l - mean_len) ** 2 for l in lengths) / len(lengths)
        std_len = variance ** 0.5
        sentence_length_cv = std_len / mean_len if mean_len > 0 else 0
    else:
        sentence_length_cv = 0.5  # not enough data, assume OK

    # Transition opener ratio
    transition_starts = 0
    for para in paragraphs:
        first_word = para.split()[0].lower().strip(".,;:!?\"'()") if para.split() else ""
        if first_word in TRANSITION_OPENERS:
            transition_starts += 1
    transition_ratio = transition_starts / len(paragraphs) if paragraphs else 0

    # Fiction AI tells
    fiction_tells = []
    for pattern in FICTION_AI_TELLS:
        matches = re.findall(pattern, text, re.IGNORECASE)
        if matches:
            fiction_tells.append((pattern[:40], len(matches)))
    fiction_tell_count = sum(c for _, c in fiction_tells)

    # Show-don't-tell violations
    telling_count = 0
    for pattern in TELLING_PATTERNS:
        telling_count += len(re.findall(pattern, text, re.IGNORECASE))

    # Structural AI tics (rhetorical formulas)
    structural_tics = []
    for pattern in STRUCTURAL_AI_TICS:
        matches = re.findall(pattern, text, re.IGNORECASE)
        if matches:
            structural_tics.append((pattern[:40], len(matches)))
    structural_tic_count = sum(c for _, c in structural_tics)

    # Chinese AI tells / telling / banned words
    chinese_tells = []
    for pattern in CHINESE_AI_TELLS:
        matches = re.findall(pattern, text)
        if matches:
            chinese_tells.append((pattern[:40], len(matches)))
    chinese_tell_count = sum(c for _, c in chinese_tells)

    chinese_telling_count = 0
    for pattern in CHINESE_TELLING:
        chinese_telling_count += len(re.findall(pattern, text))

    chinese_banned_hits = []
    for w in CHINESE_BANNED:
        c = text.count(w)
        if c > 0:
            chinese_banned_hits.append((w, c))

    # Composite penalty (0 = clean, 10 = disaster)
    penalty = 0.0
    penalty += min(len(tier1_hits) * 1.5, 4.0)       # tier1: up to 4 pts
    penalty += min(tier2_cluster_count * 1.0, 2.0)    # tier2 clusters: up to 2 pts
    penalty += min(sum(c for _, c in tier3_hits) * 0.3, 2.0)  # tier3: up to 2 pts
    if em_dash_density > 15:
        penalty += min((em_dash_density - 15) * 0.3, 1.0)  # em dashes: up to 1 pt
    if not cjk_mode and sentence_length_cv < 0.3:
        penalty += 1.0  # uniform sentence length (English only)
    if not cjk_mode and transition_ratio > 0.3:
        penalty += min(transition_ratio * 2, 1.0)  # transition abuse (English only)
    penalty += min(fiction_tell_count * 0.3, 2.0)
    penalty += min(telling_count * 0.2, 1.5)
    penalty += min(structural_tic_count * 0.5, 2.0)
    penalty += min(chinese_tell_count * 0.4, 2.5)      # 中文 AI 套路
    penalty += min(chinese_telling_count * 0.3, 1.5)   # 中文告知
    penalty += min(sum(c for _, c in chinese_banned_hits) * 0.5, 1.5)

    penalty = min(penalty, 10.0)

    return {
        "tier1_hits": tier1_hits,
        "tier2_hits": tier2_hits,
        "tier2_clusters": tier2_cluster_count,
        "tier3_hits": tier3_hits,
        "fiction_ai_tells": fiction_tells,
        "structural_ai_tics": structural_tics,
        "telling_violations": telling_count,
        "chinese_ai_tells": chinese_tells,
        "chinese_telling_violations": chinese_telling_count,
        "chinese_banned_hits": chinese_banned_hits,
        "em_dash_density": round(em_dash_density, 2),
        "sentence_length_cv": round(sentence_length_cv, 3),
        "transition_opener_ratio": round(transition_ratio, 3),
        "slop_penalty": round(penalty, 2),
    }


def load_file(path):
    """Load a text file, return empty string if missing."""
    try:
        return Path(path).read_text()
    except FileNotFoundError:
        return ""


def load_layer_files():
    """Load all planning layer files."""
    return {
        "voice": load_file(BASE_DIR / "voice.md"),
        "world": load_file(BASE_DIR / "world.md"),
        "characters": load_file(BASE_DIR / "characters.md"),
        "outline": load_file(BASE_DIR / "outline.md"),
        "canon": load_file(BASE_DIR / "canon.md"),
    }


def load_chapter(n):
    """Load a single chapter file."""
    return load_file(CHAPTERS_DIR / f"ch_{n:02d}.md")


def load_all_chapters():
    """Load all chapter files in order."""
    chapters = {}
    for f in sorted(glob.glob(str(CHAPTERS_DIR / "ch_*.md"))):
        num = int(re.search(r'ch_(\d+)', f).group(1))
        chapters[num] = Path(f).read_text()
    return chapters


def call_judge(prompt, max_tokens=2000):
    """Call the judge LLM via local Claude CLI bridge."""
    sys.path.insert(0, str(BASE_DIR))
    from llm import call_judge as _llm_call_judge
    return _llm_call_judge(
        prompt,
        system="你是一名严苛的当代华语文学编辑。"
               "你以精确的标准评估小说。回复必须是合法 JSON——"
               "不要 markdown 围栏，不要前言，只输出 JSON 对象。",
        max_tokens=max_tokens,
    )


def parse_json_response(text):
    """Extract JSON from a response that might have markdown fences or trailing text."""
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r'^```\w*\n?', '', text)
        text = re.sub(r'\n?```$', '', text)
    # Find the outermost JSON object
    start = text.find('{')
    if start == -1:
        raise ValueError("No JSON object found in response")
    # Walk forward to find the matching closing brace
    depth = 0
    in_string = False
    escape = False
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
        if c == '{':
            depth += 1
        elif c == '}':
            depth -= 1
            if depth == 0:
                return json.loads(text[start:i+1], strict=False)
    # Fallback: try loading as-is, with strict=False to handle control chars
    try:
        return json.loads(text, strict=False)
    except json.JSONDecodeError:
        # Last resort: fix common issues (literal newlines in strings)
        fixed = re.sub(r'(?<!\\)\n', '\\n', text)
        return json.loads(fixed, strict=False)


# --- Foundation Evaluation ---

FOUNDATION_PROMPT = """评估这部当代现实主义中文小说的策划文件。

打分校准（评分前必读）：

  9-10：一个月密集编辑工作也无法再提升。已是出版水准。
        你能说出具体哪本已出版的小说与之相竞。10 分留给真正
        让你意外的作品。
  7-8： 扎实。一个有经验的作家可以据此起笔，几乎不需要再发明。
        漏洞存在但都是可枚举的小问题。
  5-6： 能用但单薄。作家需要在写的过程中临场补不少东西。
        要么大窟窿，要么处处是套路化选择。
  3-4： 草稿状态。问号比答案多。起笔前需要大量补充。
  1-2： 占位/桩。还不能用来写。
  0：   空缺或缺失。

  8 分以上要求"零重大漏洞"。9 分以上要求你认真挑刺都难找出问题。
  评分宁低勿高。

强制要求：评每一个维度时，必须先指出：
  (a) 这一项最大的"漏洞/弱点"是什么；
  (b) 一条具体的、可执行的改进建议。
  如果你认为没有漏洞，必须解释为什么。

声音定义（voice.md）：
{voice}

世界设定（world.md）：
{world}

人物档案（characters.md）：
{characters}

提纲（outline.md）：
{outline}

设定档（canon.md，已确立的硬事实）：
{canon}

交叉检查（评分前先做）：
1. 把所有示例对白对照"AI 套路"模式过一遍：
   - 跨人物重复的句式套路（"不是 X，是 Y"、"要么 X，要么 Y"、
     "这是两件事"等等）
   - 伪装成"人物声音"的 AI 修辞习气
   - 多个角色共用同一套句法 → 扣 character_distinctiveness
2. 检查"负空间"——缺什么？
   - 设定里有没有窟窿，会卡住某场具体戏？
     （例：如果主角的某个关键能力没有边界，结局怎么办？）
   - 剧情需要的角色，存不存在？
   - 提纲要求的场景，世界设定能不能托住？
3. "便宜的留白" vs "刻意的悬念"：
   - 便宜：本该具体的地方写"细节待定"
   - 刻意：作者知道答案，只是不告诉读者
   策划文件如果回避一个写场景必须回答的问题，那是漏洞，
   不是冰山。
4. 设定档自洽性：
   - 交叉核对日期、年龄、时间线
   - 人物背景是否前后一致
   - 文件之间有无事实冲突

评以下维度（每项给 gap + fix）：

世界与质感：
- world_specificity：世界是否落到具体的感官与器物层面？
  这个故事发生的城市/街区/职业空间，是否有专属的气味、
  声音、光线、用语？换一个城市/年代是否照样成立？
  能不能模拟一场具体场景而不需要额外发明设定？
- social_texture：阶级、收入、行业、政策、世代——这些
  是否构成具体的压力源？人物的处境是否被时代具体地约束？
  现实的"摩擦力"是否足够具体可写？
- world_history：背景史与当下张力的因果关系。每一段历史
  应能映射到当下的人物动机或矛盾。不可与剧情相连的"装饰
  史"反而扣分。

人物：
- character_depth：伤口/欲望/需要/谎言链条是否因果相扣？
  谎言必须从伤口逻辑地长出来；欲望必须是对谎言的错误解决；
  需要必须正面对抗欲望。检查每条链是否有逻辑断点。
  也检查：是否有该有这些链条却没有的角色？
- character_distinctiveness：删去所有对白标签后，能否凭句式
  分辨说话人？跨人物的结构性公式（"X. Not Y." / 工整反话等）
  是否有重复？比喻域是否有重叠？说话方式是否符合身份背景？
- character_secrets：每个主要角色的秘密，揭开是否会改变剧情
  走向？模糊的秘密（"他知道得比说的多"）扣分；具体的秘密
  （"他知道 X，一旦说出会作废 Y"）加分。

结构：
- outline_completeness：每章是否有节拍、视角、情绪弧、
  尝试-失败循环类型？三幕结构是否站得住？空 = 0；
  无幕节构 < 5。
- foreshadowing_balance：每条埋下的线是否有计划的回收？
  "伏笔"必须被"登记追踪"才算数——只是模糊散落在其它文档
  里的暗示不算。

工艺：
- internal_consistency：主动找矛盾。交叉核对日期、年龄、人物
  数量、地点。一处大矛盾封顶 6；三处以上封顶 4。
- voice_clarity：声音定义必须具体且可操作。示例段必须示范
  这种声音；反例段必须划出边界。如果示例段本身有 AI 套路，
  扣分。
- canon_coverage：事实是否登记、出处清晰、足够细以便发现矛盾？
  如果作家在第 5 章新引入一条事实，是否能在 canon 里核对？
  是否有别处出现却未进 canon 的关键事实？
- theme_grounding：主题是否落到具体的细节、行动、物件、价值
  冲突上？还是停留在抽象口号？模糊主题（"关于自由"）扣分；
  具体冲突（"这一代年轻人在体制门外的等待"）加分。

回复 JSON：
{{
  "world_specificity": {{"score": N, "gap": "最大弱点", "fix": "具体改进", "note": "..."}},
  "social_texture": {{"score": N, "gap": "...", "fix": "...", "note": "..."}},
  "world_history": {{"score": N, "gap": "...", "fix": "...", "note": "..."}},
  "character_depth": {{"score": N, "gap": "...", "fix": "...", "note": "..."}},
  "character_distinctiveness": {{"score": N, "gap": "...", "fix": "...", "note": "..."}},
  "character_secrets": {{"score": N, "gap": "...", "fix": "...", "note": "..."}},
  "outline_completeness": {{"score": N, "gap": "...", "fix": "...", "note": "..."}},
  "foreshadowing_balance": {{"score": N, "gap": "...", "fix": "...", "note": "..."}},
  "internal_consistency": {{"score": N, "gap": "...", "fix": "...", "note": "..."}},
  "voice_clarity": {{"score": N, "gap": "...", "fix": "...", "note": "..."}},
  "canon_coverage": {{"score": N, "gap": "...", "fix": "...", "note": "..."}},
  "theme_grounding": {{"score": N, "gap": "...", "fix": "...", "note": "..."}},
  "slop_in_planning_docs": {{"found": ["示例对白/声音范例/人物描述里发现的 AI 套路"], "note": "..."}},
  "contradictions_found": ["文件之间的事实矛盾"],
  "overall_score": N,
  "weakest_dimension": "...",
  "top_3_improvements": ["按收益排序的 3 条最高杠杆改进"]
}}

权重：世界与质感 30%、人物 30%、结构 20%、工艺 20%。
世界单薄但提纲完整 比 世界扎实但提纲不全 更差。

最终检查：如果 overall_score > 7，回头读一遍你列出的 gap。
任何一条 gap 如果会让作家在写场景时被迫停下来发明设定，你的
分就太高了，往下调。
"""


def evaluate_foundation():
    layers = load_layer_files()
    prompt = FOUNDATION_PROMPT.format(**layers)
    raw = call_judge(prompt, max_tokens=16000)
    return parse_json_response(raw)


# --- Chapter Evaluation ---

CHAPTER_PROMPT = """评估这部当代现实主义中文小说的某一章，对照策划文件给分。

打分校准：
  9-10：你读过的已出版当代华语小说里最好那一档。能说出具体
        哪一章可与之相比，否则不要给 9+。
  7-8： 扎实，编辑润色后可出版。具体瑕疵存在但不破坏阅读体验。
  5-6： 能用但平。一份合格的草稿，需要大改。本该具体的地方写
        得通用，本该冒险的地方走了安全路线。
  3-4： 重大问题。声音断裂、节拍漏掉、文笔通用。
  1-2： 不可用。重写。

  AI 生成草稿的中位分应是 6。
  7 = 做出了通用 AI 草稿做不出的东西。
  8 = 人类编辑会保留并只给小批注。
  大多数维度应在 6-7 之间。8+ 留给真正的卓越。

强制要求：每个维度必须指出：
  (a) 最弱的瞬间——精确引用具体句子或段落（中文原文）；
  (b) 怎么改才会更好——具体的改写建议，不要泛泛而谈。
  如果你觉得每句都完美，那是你没读仔细。

声音定义（voice.md）：
{voice}

世界设定（摘要）：
{world}

人物档案：
{characters}

设定档（已确立的硬事实——违反 = bug）：
{canon}

本章对应的提纲条目：
{chapter_outline}

上一章末尾（最后约 1500 字）：
{prev_chapter_tail}

要评估的本章：
{chapter_text}

交叉检查（评分前）：
1. 引用测试：找出 3 句最强、3 句最弱（中文原文）。
   找不出 3 句弱句就再细读——每一章都有弱处。重点看：
   本可以更具体却用了通用表达；任一段的节奏单调；
   不属于人物经验的比喻；该呈现却被概述的情绪；
   该演的却被告知的转场。
2. 对白真实性：把所有对白默读一遍。像说话还是像书面语？
   人物的话是不是这个身份/年龄/处境的人会真说出来的？
3. 场景 vs 概述：多少篇幅是"在场"（一刻一刻、有动作有对白），
   多少是"概述"（叙述者在压缩时间）？概述偏多的章节即使
   文笔再好，参与感分也低。
4. AI 模式自检：
   - 段落长度过于均匀
   - 观察总是三件套（X、Y 与 Z）
   - 情绪节拍按时到位、毫无意外
   - 角色从不说错话、从不擦肩而过
   - 描写在罗列而不是选取（5 个细节胜过 2 个尖锐的）
   - 内心独白在解释场景已经演过的东西
5. 挣得的 vs 给定的：张力是通过场景挣来的，还是叙述者断言
   塞给读者的？悬念是通过真正的"留白"维持的，还是靠角色
   "正好不去想这件事"维持的？

评以下维度：

- voice_adherence：是否符合 voice.md Part 2？检查：句子节奏
  变化、词汇井、身体先于情绪原则、特定语调。引用最强的
  声音瞬间和最弱的瞬间。是否有任何段落听起来像通用文学
  腔，可以原样塞进任何一本小说？是 → 封顶 7。

- beat_coverage：提纲里的节拍是否都打到了？是被"演出来"
  还是只被"提到"？一个被一句话概述的节拍只算半中。

- character_voice：默删对白标签——能分辨说话人吗？人物
  之间是否互相串味？对白像说话还是像书面？是否有人物说
  了出乎意料的、真实的话？从不犹豫、从不说错的人物 = AI
  模式人物。

- plants_seeded：伏笔是否自然嵌入？显眼的伏笔比隐形的
  更差。看的是融合度，不是"在不在"。

- prose_quality：句式变化（连续 3 句以上以同样方式起始？）
  具体性（具体名词 > 抽象名词）。比喻来自人物经验，不是
  辞典。情绪高点处呈现而不是告知。引用最弱句并解释为什么。
  另检查：重复短语、依赖性结构、可删而不损的段落。

- continuity：是否合理承接上一章？情绪和剧情的连续性都要看。
  人物的心理状态是否可追？

- canon_compliance：把所有事实对照 canon。列出违反。
  一处大违反 → 封顶 6。检查人物名、地点、设定规则、
  时间线、已确立事件、外貌描写。

- world_integration：世界在本章是不是真的"做事"，还是只是
  装饰？换一个城市/年代用 find-replace 就能照搬的场景 →
  封顶 5。

- engagement：读者会翻下一页吗？张力来自哪里——剧情、人物、
  悬念、文笔？有没有"出乎意料"的瞬间？可预测的精彩仍是可
  预测。8+ 仅给做出了意外的章节。

回复 JSON：
{{
  "voice_adherence": {{"score": N, "weakest_moment": "引用具体弱段（中文原文）", "fix": "如何改", "note": "..."}},
  "beat_coverage": {{"score": N, "weakest_moment": "...", "fix": "...", "note": "..."}},
  "character_voice": {{"score": N, "weakest_moment": "...", "fix": "...", "note": "..."}},
  "plants_seeded": {{"score": N, "weakest_moment": "...", "fix": "...", "note": "..."}},
  "prose_quality": {{"score": N, "weakest_sentence": "引用", "fix": "改写建议", "strongest_sentence": "引用", "note": "..."}},
  "continuity": {{"score": N, "note": "..."}},
  "canon_compliance": {{"score": N, "violations": ["发现的违反"], "note": "..."}},
  "world_integration": {{"score": N, "weakest_moment": "...", "fix": "...", "note": "..."}},
  "engagement": {{"score": N, "weakest_moment": "...", "fix": "...", "note": "..."}},
  "three_weakest_sentences": ["原文 1", "原文 2", "原文 3"],
  "three_strongest_sentences": ["原文 1", "原文 2", "原文 3"],
  "ai_patterns_detected": ["发现的 AI 写作模式"],
  "overall_score": N,
  "weakest_dimension": "...",
  "top_3_revisions": ["具体可执行的修改 1", "修改 2", "修改 3"],
  "new_canon_entries": ["本章新确立的事实"]
}}

最终检查：如果 overall_score > 7，回头读你列出的 weakest_moment。
如果其中任何一条是编辑会标红的问题，你的分就太高了。AI 草稿
中位分是 6。8 = 出色。9 = 罕见。10 = 一稿不存在。
"""


def evaluate_chapter(chapter_num):
    layers = load_layer_files()
    chapter_text = load_chapter(chapter_num)
    if not chapter_text.strip():
        return {"error": f"Chapter {chapter_num} is empty or missing",
                "overall_score": 0.0}

    # Extract this chapter's outline entry (handles both English and Chinese headings)
    outline = layers["outline"]
    ch_pattern = (
        rf'###\s*(?:Ch(?:apter)?\s*{chapter_num}\b'
        rf'|第\s*{chapter_num}\s*章)'
        rf'.*?(?=###\s*(?:Ch(?:apter)?\s*\d|第\s*\d+\s*章)'
        rf'|## Act|## 第[一二三四五]幕|## Foreshadowing|## 伏笔|$)'
    )
    ch_match = re.search(ch_pattern, outline, re.DOTALL)
    chapter_outline = ch_match.group(0) if ch_match else "(outline entry not found)"

    # Load previous chapter tail
    prev_text = load_chapter(chapter_num - 1) if chapter_num > 1 else "(first chapter)"
    prev_tail = prev_text[-3000:] if len(prev_text) > 3000 else prev_text

    prompt = CHAPTER_PROMPT.format(
        voice=layers["voice"],
        world=layers["world"][:4000],  # truncate world bible
        characters=layers["characters"],
        canon=layers["canon"],
        chapter_outline=chapter_outline,
        prev_chapter_tail=prev_tail,
        chapter_text=chapter_text,
    )
    raw = call_judge(prompt, max_tokens=8000)
    result = parse_json_response(raw)

    # Mechanical slop check -- adjusts score independently of judge
    slop = slop_score(chapter_text)
    result["slop"] = slop
    if "overall_score" in result:
        adjusted = max(0, result["overall_score"] - slop["slop_penalty"])
        result["raw_judge_score"] = result["overall_score"]
        result["overall_score"] = round(adjusted, 2)

    return result


# --- Full Novel Evaluation ---

FULL_NOVEL_PROMPT = """整体评估这部当代现实主义中文小说。
你拿到了所有策划文件，以及每章的摘要与得分。

声音定义（voice.md）：
{voice}

世界设定：
{world_summary}

人物档案：
{characters}

提纲 + 伏笔登记：
{outline}

各章摘要与分数：
{chapter_summaries}

打 0-10 分（小说级维度）：
- arc_completion：人物弧是否令人信服地收束？
- pacing_curve：张力是否在全书层面正确累积与释放？
- theme_coherence：主题是否始终被具体地探索？
- foreshadowing_resolution：所有伏笔是否被回收？
- world_consistency：跨章节有无设定矛盾？
- voice_consistency：声音是否一以贯之？
- overall_engagement：是否一本"看得下去"的书？

回复 JSON：
{{
  "arc_completion": {{"score": N, "note": "..."}},
  "pacing_curve": {{"score": N, "note": "在 note 里点名拖沓的章号，例如『第 5 章』『第 12 章』"}},
  "theme_coherence": {{"score": N, "note": "..."}},
  "foreshadowing_resolution": {{"score": N, "note": "..."}},
  "world_consistency": {{"score": N, "note": "..."}},
  "voice_consistency": {{"score": N, "note": "..."}},
  "overall_engagement": {{"score": N, "note": "..."}},
  "novel_score": N,
  "weakest_dimension": "...",
  "weakest_chapter": N,
  "top_suggestion": "..."
}}
"""


def evaluate_full():
    layers = load_layer_files()
    chapters = load_all_chapters()

    if not chapters:
        return {"error": "No chapters found", "novel_score": 0.0}

    # Build chapter summaries (first/last 500 chars of each)
    summaries = []
    for num in sorted(chapters.keys()):
        text = chapters[num]
        char_count = _count_chars(text)
        head = text[:500]
        tail = text[-500:] if len(text) > 500 else ""
        summaries.append(
            f"第 {num} 章（{char_count} 字）：\n"
            f"  开头：{head}...\n"
            f"  结尾：...{tail}\n"
        )

    prompt = FULL_NOVEL_PROMPT.format(
        voice=layers["voice"],
        world_summary=layers["world"][:3000],
        characters=layers["characters"],
        outline=layers["outline"],
        chapter_summaries="\n".join(summaries),
    )
    raw = call_judge(prompt)
    return parse_json_response(raw)


# --- Main ---

def main():
    parser = argparse.ArgumentParser(description="Evaluate the novel")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--phase", choices=["foundation"],
                       help="Evaluate planning documents")
    group.add_argument("--chapter", type=int,
                       help="Evaluate a specific chapter number")
    group.add_argument("--full", action="store_true",
                       help="Evaluate the entire novel")
    args = parser.parse_args()

    if args.phase == "foundation":
        result = evaluate_foundation()
        score_key = "overall_score"
    elif args.chapter is not None:
        result = evaluate_chapter(args.chapter)
        score_key = "overall_score"
    elif args.full:
        result = evaluate_full()
        score_key = "novel_score"

    # Print structured output
    print("---")
    if score_key in result:
        print(f"{score_key}: {result[score_key]}")
    for key, val in result.items():
        if key == score_key:
            continue
        if isinstance(val, dict):
            print(f"{key}: {val.get('score', 'N/A')} -- {val.get('note', '')}")
        else:
            print(f"{key}: {val}")

    # Save full eval log
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    mode = args.phase or (f"ch{args.chapter:02d}" if args.chapter else "full")
    log_path = EVAL_LOG_DIR / f"{timestamp}_{mode}.json"
    with open(log_path, "w") as f:
        json.dump(result, f, indent=2)
    print(f"\neval_log: {log_path}")


if __name__ == "__main__":
    main()
