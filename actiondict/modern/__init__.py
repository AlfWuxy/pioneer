"""离线运行 R10、R11 与 R11-E.1，分开返回篇级提名和机器定位。"""

from functools import lru_cache

from . import _entry, _r10, _r11

__all__ = ["analyze", "review_context", "review_extras"]
_VERSIONS = ("R10", "R11", "R11-E.1")
_STEP_FIELDS = ("act", "object", "actor", "direction", "instance", "condition")


def _validate(text):
    if not isinstance(text, str) or not text.strip():
        raise ValueError("正文须为非空字符串")


@lru_cache(maxsize=1)
def review_context():
    """返回供复读检索使用的模块与只读约定的共享索引。仅缓存规则，不缓存输入。"""
    lexicon = _r10.Lexicon()
    lexicon.frames_by_id = {f["frame_id"]: f for c in lexicon.core.values() for f in c["frames"]}
    return _r11, lexicon


def _project(text, mentions, version):
    # 不返回触发原句、条件、联系人、原文摘要或其他可直接复原文本的字段。
    trail = []
    signatures = {}
    exploratory = version == "R11-E.1"
    for m in mentions:
        start, end = m["start"], m["end"]
        if not 0 <= start < end <= len(text):
            raise ValueError("主锚点位置无效")
        kind = m["kind"]
        entries, risks, access = [], [], m["access_kind"]
        if exploratory and kind == "S":
            inspection = _entry.audit_entry(m, text, _r11)
            if inspection["review"]:
                kind = "U"
            entries, risks = inspection["positions"], inspection["reasons"]
            access = "|".join(inspection["access_kinds"])
            regions = [m["clause_span"], *m["support"]]
            for _, x, y in entries:
                if not (0 <= x < y <= len(text) and any(a <= x < y <= b for a, b in regions)):
                    raise ValueError("服务入口位置无效")

        item = {
            "start": start,
            "end": end,
            "kind": kind,
            "prior": m["kind"] if exploratory else m.get("prior_kind", m["kind"]),
            "core": m["core_id"],
            "rule": m["rule"],
            "prior_rule": m.get("prior_rule", m["rule"]),
            "frame": m["frame"] or "",
            "patterns": m["pattern_ids"],
            "clause": m["clause_span"],
            "support": m["support"],
            "verb": m["verb_span"],
            "obj": m["object_span"],
            "direction": m["direction"],
            "access": access,
            "entries": entries,
            "risks": risks,
        }
        if kind in {"A", "S", "P"}:
            if exploratory:
                # E.1 先统一空格和大小写，再分开居民与公众。只需判断相等，键留在内存。
                key = (kind == "P",) + tuple(
                    " ".join(str(m.get(k, "")).casefold().split()) for k in _STEP_FIELDS
                )
                item["step"] = signatures.setdefault(key, f"s{len(signatures) + 1:03d}")
            else:
                # 只在 R10 步骤键包含核心号。保留各自原来的篇内编号。
                item["step"] = m["step_id"]
        trail.append(item)

    signals = {m["kind"] for m in trail}
    actions = [m for m in trail if m["kind"] in {"A", "S"}]
    return {
        "status": "Yes" if actions else "Check" if "U" in signals else "No",
        "primary": int(bool(actions)),
        "explicit": int("A" in signals),
        "service": int("S" in signals),
        "public": int("P" in signals),
        "uncertain": int("U" in signals),
        "n_actions": len(actions),
        "n_steps": len({m["step"] for m in actions}),
        "trail": trail,
    }


def analyze(text, version="R11-E.1"):
    """按版本提名。n_actions 为居民行动提及数，n_steps 为机器合并的步骤数。位置为 Unicode 左闭右开。"""
    _validate(text)
    if version not in _VERSIONS:
        raise ValueError("仅支持 " + " / ".join(_VERSIONS))
    engine, lexicon = review_context()
    if version == "R10":
        mentions, _ = _r10.analyze(lexicon, text)
    else:
        mentions = engine.analyze(lexicon, text, include_supplements=(version == "R11"))
    return _project(text, mentions, version)


def review_extras(text):
    """独立扫描 D01 至 D16。只给出复读位置，不参与 E.1 的篇级提名。"""
    _validate(text)
    rules = _r11.load_more()
    hits = []
    for a, b in _r10.sentences(text):
        for u, v in _r10.parts(text[a:b]):
            offset = a + u
            clause = text[offset : a + v]
            for code, core, _, _, regex in rules:
                for hit in regex.finditer(clause):
                    hits.append(
                        {
                            "start": offset + hit.start(),
                            "end": offset + hit.end(),
                            "code": code,
                            "core": core,
                        }
                    )
    return sorted(hits, key=lambda h: (h["start"], h["end"], h["code"]))
