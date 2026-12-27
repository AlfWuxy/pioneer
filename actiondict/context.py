"""独立的二读提示。动宾词距和提供语境的句子距离是两件事。"""
from collections import defaultdict
import re

from .modern import review_context, review_extras


def _supports(groups, text):
    return all(any(f" {form} " in text for form in group) for group in groups)


def _context_hits(text):
    """保留同句其他分句及相邻一句的领域词。绝不借来受众、时效、否定或执行者。"""
    engine, lexicon = review_context()
    sentences = list(engine.base.sentences(text))
    views = [" " + engine.base.plain(text[a:b]) + " " for a, b in sentences]
    for i, (a, b) in enumerate(sentences):
        for u, v in engine.base.parts(text[a:b]):
            clause = text[a + u:a + v]
            hits, rejected = lexicon.match(clause)
            for pair in rejected:
                if pair["blocked"] != "co_anchor" or pair["gap"] > 9:
                    continue
                item = lexicon.rules[pair["pid"]]
                if not item["_co"] or item["route"] == "trace_only" or pair["core"].startswith("K-PUB"):
                    continue
                if pair["start"] < pair["obj_end"] and pair["obj_start"] < pair["end"]:
                    continue
                start = a + u + min(pair["start"], pair["obj_start"])
                end = a + u + max(pair["end"], pair["obj_end"])
                sources = [i] if _supports(item["_co"], views[i]) else [
                    j for j in (i - 1, i + 1) if 0 <= j < len(views) and _supports(item["_co"], views[j])
                ]
                if not sources:
                    continue
                flags = set()
                if item.get("weak_verb"):
                    flags.add("weak")
                if pair["nominal"]:
                    flags.add("nominal")
                if any(y["core"] == pair["core"] for y in hits):
                    flags.add("parallel")
                if len(sources) > 1:
                    flags.add("both_sides")
                cues = engine.attrs(clause, lexicon)
                if not cues & {"request", "named", "imperative", "generic", "passive", "route", "advice"}:
                    flags.add("no_direct_cue")
                for j in sources:
                    lo, hi = sentences[j]
                    gap = text[hi:a] if j < i else text[b:lo] if j > i else ""
                    risk = flags.copy()
                    if re.search(r"\n\s*\n", gap):
                        continue
                    if "\n" in gap:
                        risk.add("newline")
                    if any(f" {term} " in views[j] for term in item["_not"]):
                        if i != j:
                            continue
                        # 同句异分句也可能出现排除词。留下风险提示，便于和原来的位置集对照。
                        risk.add("exclusion_in_same_sentence")
                    risk.update((cues | engine.attrs(text[lo:hi], lexicon)) &
                                {"expired", "past", "uncertain", "other", "offtopic", "institution"})
                    if pair["pid"] == "K-R05-05/p5":
                        risk.add("verify_issue_and_recipient")
                    yield dict(start=start, end=end, rule=pair["pid"], source=[lo, hi],
                               distance=j-i, gap=pair["gap"], risks=sorted(risk))


def split_windows(hits):
    """按同篇内的主坐标去重。九词增量不重复列出六词已有的位置。"""
    groups = defaultdict(list)
    for hit in hits:
        if type(hit["gap"]) is not int or hit["gap"] < 0:
            raise ValueError("词距必须为非负整数")
        if hit["gap"] <= 9:
            groups[hit["start"], hit["end"]].append(hit)

    result = {"through_6": [], "only_7_to_9": []}
    for (a, b), links in sorted(groups.items()):
        early = [r for r in links if r["gap"] <= 6]
        target = "through_6" if early else "only_7_to_9"
        # 第一轮看不到长窗口才找到的关联。第二轮只列真正新增的位置。
        result[target].append(dict(start=a, end=b, links=early or links))
    return result


def review(text, stage):
    """只读。按需显示六词、七至九词净增量，或独立的 D 类提示。"""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("正文须为非空字符串")
    if stage == "extras":
        prompts = review_extras(text)
    elif stage in ("through_6", "only_7_to_9"):
        prompts = split_windows(_context_hits(text))[stage]
    else:
        raise ValueError("未知复读阶段")
    return {"stage": stage, "prompts": prompts}
