"""反查读者语气中的复读线索。不产生新的篇级或步骤判定。"""
import argparse
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))

from actiondict import analyze, modern, relations
from actiondict.modern import _r10 as base

OLD, NEW = "R11-E.2", "R11-E.3.8"
# 前四组不查动作词表。语气之后的词可能是系词、引述或叙述的一部分。
_WORD = r"(?P<head>[a-zA-Z]+(?:['’\-][a-zA-Z]+)*)\b"
_AUX = (r"(?:can|may|must|should|need to|have to|will need to|"
        r"are (?:able|allowed|required|invited|encouraged|asked|urged|advised|eligible|welcome) to)")
_LEAD = (r"""^\s*(?:[“‘"'•*–—-]\s*|\d+[.)]\s*)*"""
         r"(?:(?:if|when|before|after|once|unless|until)\b[^,;!?]+,\s*)?")
_AVOID = r"(?:do\s+not|don['’]t|never|refrain\s+from)"
_REMIND = r"(?:please|make\s+sure\s+to|remember\s+to|be\s+sure\s+to)"
# 连续提示、否定和副词本身不能替代动作。结尾断言防止回溯到没有后文的修饰词。
_PREFIX = (r"(?:" + _REMIND + "|" + _AVOID +
           r"|now|also|still|immediately|directly|first|then|always|not|only|instead|safely)")
_NEXT = r"\s+(?:" + _PREFIX + r"\s+)*(?!" + _PREFIX + r"\b)"
_PATTERNS = {
    "choice": relations._PERSON + r"(?:\s+(?:now|also|still))?\s+" + _AUX + _NEXT,
    "request": (r"\b(?:ask(?:s|ed|ing)?|urg(?:e[sd]?|ing)|warn(?:s|ed|ing)?|advis(?:e[sd]?|ing)|"
                r"encourag(?:e[sd]?|ing)|remind(?:s|ed|ing)?|instruct(?:s|ed|ing)?|order(?:s|ed|ing)?|tell(?:s|ing)?)\s+"
                r"(?:(?:the|all|affected|local|eligible|displaced)\s+)*"
                + relations._PERSON + r"\s+to" + _NEXT),
    "direct": r"\b(?:" + _REMIND + r"|you (?:shouldn['’]t|mustn['’]t))" + _NEXT,
    "avoid": _LEAD + _AVOID + _NEXT,
    # 裸祈使式沿用既有动作表达。否定式单列，避免重复。
    "command": _LEAD + r"(?!" + _PREFIX + r"\b)(?=" + base.ACT + r"\b)",
}
CUES = {k: re.compile(v + _WORD, re.I | re.ASCII) for k, v in _PATTERNS.items()}
POSITIVE = {"A", "S", "P"}
DIRECT = {"verb", "other_positive", "pending"}


@lru_cache(maxsize=1)
def priority_ids():
    with (ROOT / "dictionary" / "rules.csv").open(encoding="utf-8", newline="") as f:
        return frozenset(r["rule"] for r in csv.DictReader(f) if r["priority"])


def heads(sentence):
    """同一词头只报一次。坐标在句内，按起止位置排序。"""
    groups = defaultdict(set)
    for label, pattern in CUES.items():
        for match in pattern.finditer(sentence):
            groups[match.span("head")].add(label)
    return [(pos, sorted(groups[pos])) for pos in sorted(groups)]


def overlap(p, q):
    return bool(p) and max(p[0], q[0]) < min(p[1], q[1])


def locate(trail, spot):
    """依次找肯定的动作位置、其他肯定位置、待核位置、其余已记录位置。"""
    kinds = set()
    for item in trail:
        verbs = [item.get("verb"), item.get("route_verb"),
                 *(v[1:] for v in item.get("contact_methods", []))]
        if any(overlap(v, spot) for v in verbs):
            if item["kind"] in POSITIVE:
                return "verb"
            kinds.add(item["kind"])
        elif any(overlap(v, spot) for v in [(item["start"], item["end"]), item.get("obj"),
                                             item.get("route_target")]):
            kinds.add(item["kind"])
    if kinds & POSITIVE:
        return "other_positive"
    if "U" in kinds:
        return "pending"
    return "background" if kinds else "apart"


def supports(item):
    # 只查已记录的辅助位置。整条分句不作为动作关系的依据。
    for key in ("support", "condition_cues", "verb_candidates", "directive_candidates",
                "part_only_candidates", "issues", "information", "components"):
        yield from item.get(key) or []
    for key in ("cue", "purpose_span", "issue", "recipient_span", "scope_source",
                "referent_span", "method_span", "candidate_span", "context", "against_span",
                "examples_span", "availability_span", "alternative_cue", "acceptance"):
        yield item.get(key)


def context(trail, spot, sentence):
    related = [r for r in trail if r["kind"] in POSITIVE or r["kind"] == "U"]
    for item in related:
        for p in supports(item):
            if (isinstance(p, (list, tuple)) and len(p) == 2 and
                    all(type(n) is int for n in p) and overlap(p, spot)):
                return "support"
    if any(sentence[0] <= r["start"] < sentence[1] for r in related):
        return "same_sentence"
    return "separate"


def priorities(sentence, spot, lexicon):
    """保留模板编号与受阻类别，绝不输出触发词或实际排除词。"""
    links = defaultdict(set)
    selected = priority_ids()
    for unit, ranges in (("sentence", [(0, len(sentence))]), ("part", base.parts(sentence))):
        for a, b in ranges:
            if not a <= spot[0] < spot[1] <= b:
                continue
            local = (spot[0] - a, spot[1] - a)
            part = sentence[a:b]
            good, rejected = lexicon.match(part)
            for r in good + rejected:
                if r["pid"] in selected and overlap((r["start"], r["end"]), local):
                    flag = r["blocked"].split(":")[0] if r["blocked"] else r["route"]
                    links[r["pid"]].add(unit + "." + flag)
            for f in lexicon.event_matches(part):
                if f["frame_id"] in selected and overlap(f["verb_span"], local):
                    links[f["frame_id"]].add(unit + ".frame")
    return {k: sorted(links[k]) for k in sorted(links)}


def audit(text, *, details=False):
    """用相同输入独立运行两个固定版本。提示只包含双方均未直接定位的词头。"""
    old = analyze(text, OLD)["trail"]
    new = analyze(text, NEW)["trail"]
    _, lexicon = modern.review_context()
    counts = Counter(sentences=0, heads=0, linked=0, review=0, support=0,
                     same_sentence=0, separate=0, with_priority=0)
    prompts = []
    for a, b in base.sentences(text):
        counts["sentences"] += 1
        sentence = text[a:b]
        for pos, labels in heads(sentence):
            counts["heads"] += 1
            spot = [a + pos[0], a + pos[1]]
            left, right = locate(old, spot), locate(new, spot)
            if left in DIRECT or right in DIRECT:
                counts["linked"] += 1
                continue
            where = context(new, spot, (a, b))
            links = priorities(sentence, pos, lexicon)
            counts["review"] += 1
            counts[where] += 1
            counts["with_priority"] += bool(links)
            if details:
                prompts.append(dict(sentence=[a, b], head=spot, voice=labels, old=left,
                                    now=right, context=where, priority=links))
    report = {"before": OLD, "after": NEW, "counts": dict(counts)}
    if details:
        report["prompts"] = prompts
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true", help="另外显示待复读的本机位置和规则代码，请勿上传")
    args = parser.parse_args()
    if sys.stdin.isatty():
        parser.error("请通过标准输入传入一篇 UTF-8 正文")
    try:
        result = audit(sys.stdin.buffer.read().decode("utf-8"), details=args.details)
    except Exception:
        # 输入错误和分析错误都不回显数据，也不能冒充零条提示。
        parser.exit(2, "未能完成核对。请检查 UTF-8 输入、程序和规则表。\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
