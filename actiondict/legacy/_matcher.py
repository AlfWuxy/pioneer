"""V2 及两份十一月快照的词法条件、分句规则和位置配对。"""

import re


# 词距按两项首词的索引计算。标点占位置，不计入词距。
TOKEN_RE = re.compile(r"[A-Za-z0-9]+(?:'[A-Za-z]+)?|[^\sA-Za-z0-9]")

# 三版共用的受众和指令条件。
PUBLIC_ACTOR = re.compile(
    r"\b(residents?|homeowners?|home\s+owners?|property\s+owners?|survivors?|"
    r"victims?|families|people|public|you|your|tenants?|renters?|borrowers?|"
    r"policyholders?|claimants?|applicants?|business\s+owners?|beachgoers?)\b",
    re.I,
)
DIRECTIVE = re.compile(
    r"\b(should|must|can|may|need\s+to|are\s+(?:urged|advised|encouraged|eligible|required|asked)|"
    r"urge[sd]?|advis(?:e|es|ed)|encourage[sd]?|please|how\s+to|do\s+not|don't|never|"
    r"is\s+required|are\s+required|strongly\s+encouraged)\b",
    re.I,
)
_IMPERATIVE_VERBS = (
    r"(?:do\s+not|don't|never|"
    r"leave|evacuate|stay|call|visit|apply|file|submit|"
    r"wear|avoid|keep|get|check|monitor|prepare|pack|complete|register|sign\s+up|"
    r"fill|wet|wash|hire|verify|document|contact|request|schedule|upload|"
    r"opt\s+in|opt\s+out|enroll|report|collect|text|show|bring|present|use|pick\s+up|"
    r"heed|obey|follow|"
    r"make\s+sure|"
    r"go|move|seal|test)"
)
IMPERATIVE_START = re.compile(rf"^\s*(?:please\s+)?{_IMPERATIVE_VERBS}\b", re.I)
PASSIVE_PROCEDURE = re.compile(
    r"\b(?:applications?|claims?|forms?|requests?|appeals?|permits?|documents?)\b"
    r"[^.!?;]{0,40}?\b(?:may|can|must|should)\s+be\s+"
    r"(?:submitted|filed|completed|sent|returned|made|uploaded|requested)\b",
    re.I,
)

# 物资可用性及进入资格。
RECOVERY_RESOURCE = re.compile(
    r"\b(?:"
    r"sandbags?|sand\s+bags?|free\s+sandbags?|"
    r"personal\s+protective\s+equipment|\bppe\b|"
    r"n95|kn95|respirators?|face\s+masks?|"
    r"right\s+of\s+entry(?:\s+form)?s?|\broe\b(?:\s+forms?)?|entry\s+forms?|"
    r"(?:entry|access|resident)\s+pass(?:es)?|proof\s+of\s+residence|"
    r"burn[-\s]?area\s+access\s+pass|"
    r"emergency\s+(?:kit|supplies)|go[-\s]?bags?|disaster\s+supply\s+kits?"
    r")\b",
    re.I,
)
ENABLEMENT_LEMMA = re.compile(
    r"\b(?:available|are\s+available|remain\s+available|provided|offered|"
    r"distributed|distributing|providing|offering)\b",
    re.I,
)
ENABLEMENT_REJECT = re.compile(
    r"\b(?:more\s+information\s+is\s+available|tickets?\s+are\s+available|"
    r"lottery|prize|homes?\s+available|widely\s+available)\b",
    re.I,
)
PUBLIC_ENABLEMENT_BENEFICIARY = re.compile(
    r"\b(?:available|provided|distributed|offered)\b.{0,40}\b(?:to\s+)?(?:residents?|homeowners?|the\s+public|people|survivors?)\b|"
    r"\b(?:residents?|homeowners?|the\s+public)\b.{0,40}\b(?:can\s+get|can\s+obtain|may\s+obtain|can\s+pick\s+up)\b",
    re.I,
)
ENTRY_REQUIRED = re.compile(r"\b(?:is|are|still)?\s*required\b", re.I)
ENTRY_DOCUMENT = re.compile(
    r"\b(?:entry|access|resident)?\s*pass(?:es)?|proof\s+of\s+residence|right\s+of\s+entry|\broe\b\b", re.I
)

# 仅过滤匹配到的非居民行为区间。
NON_RESIDENT_PERFORMER = (
    r"(?:officials?|authorities|county|city|state|agency|agencies|department|"
    r"corps|crews?|workers?|volunteers?|nonprofits?|charit(?:y|ies)|"
    r"red\s+cross|fema|epa|sba|national\s+guard|deputies|firefighters?|"
    r"contractors?|utilit(?:y|ies)|company|companies)"
)
COMPLETED_ACTION = (
    r"(?:distribut(?:e|es|ed|ing)|preposition(?:s|ed|ing)?|position(?:s|ed|ing)?|"
    r"deploy(?:s|ed|ing)?|install(?:s|ed|ing)?|provid(?:e|es|ed|ing)|"
    r"hand(?:s|ed|ing)?\s+out|deliver(?:s|ed|ing)?|set(?:s|ting)?\s+up|"
    r"open(?:s|ed|ing)?|clear(?:s|ed|ing)?|remov(?:e|es|ed|ing)|haul(?:s|ed|ing)?)"
)
INSTITUTION_ACTION = re.compile(
    r"\b" + NON_RESIDENT_PERFORMER + r"\s+(?:\w+\s+){0,2}?" + COMPLETED_ACTION + r"\b", re.I
)

# 角色词不能直接充当对象。泛称还需要灾害或恢复语境。
ACTOR_NOT_OBJECT = frozenset({
    "resident", "residents", "homeowner", "homeowners", "survivor", "survivors",
    "tenant", "tenants", "renter", "renters", "victim", "victims", "owner",
    "owners", "applicant", "applicants", "claimant", "claimants",
    "people", "public", "families", "family",
})
GENERIC_OBJECTS = {
    "home", "homes", "house", "houses", "property", "claim", "claims",
    "support", "debris", "soil", "test", "tests", "information", "help",
    "area", "areas", "tables", "order", "orders", "insurance",
}
RECOVERY_CONTEXT = re.compile(
    r"\b(?:wildfire|wild\s*fire|fire|fires|burn(?:ed|t)?|burn\s+(?:zone|area|scar)|"
    r"evacuat\w+|smoke|ash|debris\s+removal|rebuild\w*|recovery|disaster|"
    r"fema|sba|insurance\s+claim|right\s+of\s+entry|palisades|eaton|altadena)\b",
    re.I,
)


def _enablement(segment):
    if ENABLEMENT_REJECT.search(segment) and not RECOVERY_RESOURCE.search(segment):
        return False
    if PUBLIC_ENABLEMENT_BENEFICIARY.search(segment):
        return True
    if RECOVERY_RESOURCE.search(segment) and ENABLEMENT_LEMMA.search(segment):
        return True
    return bool(ENTRY_REQUIRED.search(segment) and ENTRY_DOCUMENT.search(segment))


def _gate(segment):
    """顺序与历史识别器一致，返回第一个满足的条件。"""
    if PUBLIC_ACTOR.search(segment) and DIRECTIVE.search(segment):
        return "public_actor_plus_modality"
    if IMPERATIVE_START.search(segment):
        return "imperative"
    if PASSIVE_PROCEDURE.search(segment):
        return "passive_procedure"
    if _enablement(segment):
        return "public_enablement"
    return None


def _tokens(text):
    return [(m.group(), m.start(), m.end()) for m in TOKEN_RE.finditer(text)]


def _segments(text):
    # 保留分隔符和短句。被跳过的短句仍会阻断跨句配对。
    start = 0
    for m in re.finditer(r"[.!?\n;:]+", text):
        yield start, text[start:m.end()]
        start = m.end()
    if start < len(text):
        yield start, text[start:]


def _prepare(text):
    for off, raw in _segments(text):
        seg = raw.strip()
        long_enough = len(seg) >= 8
        yield {
            "text": seg,
            "base": off + raw.index(seg),
            "line_break": "\n" in raw,
            "gate": _gate(seg) if long_enough else None,
            "tokens": _tokens(seg) if long_enough else [],
            "inst": [m.span() for m in INSTITUTION_ACTION.finditer(seg)] if long_enough else [],
        }


def _hits(pattern, text, tokens):
    for match in pattern.finditer(text):
        start, end = match.span()
        for i, (_, a, b) in enumerate(tokens):
            if a <= start < b or start <= a < end:
                yield i, start, end, match.group()
                break


def _gap(tokens, a, b):
    lo, hi = sorted((a, b))
    return sum(word[0].isalnum() for word, _, _ in tokens[lo + 1:hi])


def _pairs(rules, left, gate, right=None):
    """仅在配对时连接相邻分句。返回位置时还原输入中的空白和字符偏移。"""
    text = left["text"]
    tokens = left["tokens"]
    inst = left["inst"]
    if right is not None:
        length, split, n_left = len(text), len(text) + 1, len(tokens)
        text = text + " " + right["text"]
        tokens = _tokens(text)
        inst = inst + [(s + split, e + split) for s, e in right["inst"]]

    for rule, core, action, anchor, limit in rules:
        triggers = list(_hits(action, text, tokens))
        if not triggers:
            continue
        objects = list(_hits(anchor, text, tokens))
        for ti, ts, te, _ in triggers:
            for oi, os, oe, surface in objects:
                if right is not None:
                    # 动作和对象须分居两侧，各自不能横跨分句边界。
                    if (ti < n_left) == (oi < n_left):
                        continue
                    if (ts < split) != (te <= length) or (os < split) != (oe <= length):
                        continue
                gap = _gap(tokens, ti, oi)
                if gap > limit or (abs(ts - os) < 2 and abs(te - oe) < 2):
                    continue
                start, end = min(ts, os), max(te, oe)
                obj = surface.strip().lower()
                if obj in ACTOR_NOT_OBJECT:
                    continue
                if obj in GENERIC_OBJECTS and not RECOVERY_CONTEXT.search(text):
                    continue
                if any(start < b and end > a for a, b in inst):
                    continue
                yield {
                    "kind": "candidate",
                    "rule": rule,
                    "core": core,
                    "start": left["base"] + start,
                    "end": left["base"] + end if right is None else right["base"] + end - split,
                    "gate": gate,
                    "gap": gap,
                }


def _dedupe(hits):
    # 按历史优先级保留跨度最长的候选。打平时按起点、原规则号排序。
    hits.sort(key=lambda h: (h["start"] - h["end"], h["start"], h["rule"]))
    kept = []
    for h in hits:
        if not any(h["start"] < k["end"] and h["end"] > k["start"] for k in kept):
            kept.append(h)
    return sorted(kept, key=lambda h: h["start"])


def match(text, rules, mode):
    if mode not in ("V2", "X2", "X3"):
        raise ValueError("Unknown legacy matching mode")
    segments = list(_prepare(text))
    hits = []
    for i, segment in enumerate(segments):
        if not segment["tokens"]:
            continue
        gate = segment["gate"]
        # 甲版允许从紧邻的前一句段继承受众条件。继承结果不会继续传递。
        if mode == "X3" and not gate and i:
            prev = segments[i - 1]
            if prev["gate"] and not prev["line_break"]:
                gate = "inherit_prev:" + prev["gate"]
        if gate:
            hits.extend(_pairs(rules, segment, gate))
    if mode in ("X2", "X3"):
        for left, right in zip(segments, segments[1:]):
            if left["line_break"] or not left["tokens"] or not right["tokens"]:
                continue
            gate = left["gate"] or right["gate"]
            if gate:
                hits.extend(_pairs(rules, left, "cross_clause:" + gate, right))
    return _dedupe(hits)
