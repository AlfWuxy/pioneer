"""R11-E.3.2。将同一行动的互补证据放在一起，保留真正的冲突。"""
from collections import defaultdict
import json
import re

from . import guidance as g, invitation, links, options, revision
from . import participation as part


def _identity(role, p):
    """仅对一个明确的申请别名和同一捐助/志愿动作合并。不能只凭位置相同。"""
    op = p["operation"]
    if role == "A" and op in {"application_window", "apply_fema"}:
        return role, p["direction"], "application"
    if role == "P" and op in {"volunteer", "donate"}:
        return role, p["direction"], op
    return None


def combine(items):
    groups = defaultdict(list)
    for role, p in items:
        key = _identity(role, p)
        if key is not None:
            groups[p["start"], p["end"], key].append((role, p))
        else:
            yield role, p
    for choices in groups.values():
        # 分字段保留互补证据。争议字段的所有位置另存于支持栏。
        fields = ("verb", "obj", "core", "window", "route_verb", "route_target", "information", "restrictions",
                  "acceptance", "scope_if", "main_clause", "lead_verb", "context", "recipient", "channel", "topic")
        merged, conflict, spans = {}, set(), set()
        if len({p["operation"] for _, p in choices}) > 1 and not all(
                p["core"] == "K-R06-01" and p["obj"] and p["verb"] for _, p in choices):
            conflict.add("program")
        for field in fields:
            found = [p[field] for _, p in choices if p.get(field) is not None]
            if not found:
                continue
            if all(v == found[0] for v in found):
                merged[field] = found[0]
                continue
            if field == "verb" and len({v[0] for v in found}) == 1:
                # 申请动词可带介词，献血动词可连同对象存储。只允许同起点的包含关系。
                merged[field] = min(found, key=lambda v: v[1])
                continue
            conflict.add(field)
            for v in found:
                if field in {"information", "restrictions"}:
                    spans.update(v)
                elif field == "window":
                    spans.add(v[1:])
                elif isinstance(v, tuple):
                    spans.add(v)
        # 窗口保留日期信息。有共同渠道时保留能圈出渠道的完整邀请。
        role, head = min(choices, key=lambda v: (not v[1].get("window"), not v[1].get("route_target"),
                                                not v[1].get("obj"), v[1]["cue"], json.dumps(v, sort_keys=True)))
        out = dict(head, **merged)
        notes = set(conflict)
        for _, p in choices:
            notes.update(p.get("review_fields", []))
            for field in ("risk", "pending", "audience_pending"):
                if p.get(field):
                    out[field] = True
        if conflict:
            out["risk"] = True
            for field in conflict:
                out[field] = None
        # 描述信息来源不能直接证明可在此办理。保留读者选项，渠道另核。
        if any(links._overlap(out.get("route_target"), v) for v in out.get("information") or []):
            spans.add(out["route_target"])
            if out.get("route_verb"):
                spans.add(out["route_verb"])
            out["route_target"] = out["route_verb"] = None
            notes.add("channel_purpose")
        if spans:
            out["contested"] = sorted(spans)
        if notes:
            out["review_fields"] = sorted(notes)
        yield role, out


def candidates(s, *, prepare=None):
    def proposals():
        yield from revision.candidates(s)
        for p in invitation.offers(s):
            p["risk"] = bool(part._REVIEW.search(s) or part._PAST.search(s))
            yield "P", p
        for p in invitation.reference(s):
            yield "A", p

    # 只有请求复查的版本会在合并前校对单项证据，旧版按原顺序合并。
    items = proposals()
    return combine(prepare(s, items) if prepare else items)


def tie_roles(k, p):
    # 竞争位置的去向可以多于一个。不能只取按键排序后的第一种读法。
    roles = {k} | {x[0] for x in p.get("alternatives", [])}
    if p.get("audience_pending"):
        roles |= {"A", "P"}
    return roles


def annotate(row, p, offset, old):
    revision.annotate(row, p, offset, old)
    if p.get("contested"):
        spans = {tuple(pos) for pos in row["support"]}
        spans.update(tuple(g._span(offset, pos)) for pos in p["contested"])
        row["support"] = [list(pos) for pos in sorted(spans)]
    if p.get("information"):
        row["information"] = [g._span(offset, pos) for pos in p["information"]]
    if p.get("connector"):
        row["alternative_cue"] = g._span(offset, p["connector"])
    if p.get("acceptance"):
        row["acceptance"] = g._span(offset, p["acceptance"])
    if p.get("scope_if"):
        # 列举中的逗号不终止前件。明确后件的情态动词也不属于前件。
        clause = tuple(g._span(offset, p["scope_if"]))
        conditions = {tuple(x) for x in row.get("condition_cues", []) if x[0] != clause[0]}
        row["condition_cues"] = [list(pos) for pos in sorted(conditions | {clause})]
    if p.get("restrictions"):
        conditions = {tuple(pos) for pos in row.get("condition_cues", [])}
        conditions.update(tuple(g._span(offset, pos)) for pos in p["restrictions"])
        row["condition_cues"] = [list(pos) for pos in sorted(conditions)]


def mixed_public(text):
    # 同时报道另一场山火时，不能只凭全文某处提到了目标火灾，接受所有公众动员。
    return bool(re.search(r"\bHurst fires?\b", text, re.I))


def review(text, sentence, offset, rows):
    revision.review(text, sentence, offset, rows)
    invitation.check_join(text, sentence, offset, rows)

    for row in rows:
        # 一个没有其他内容的栏目名可以和命令同形，不能据此断定正在招募。
        if row["kind"] == "P" and invitation.HEADING.fullmatch(sentence):
            g._hold(row, "heading", {"P"})
        if row["rule"] != "U.public_link":
            continue
        if re.fullmatch(r"\s*(?:please note:\s*)?there are no volunteer opportunities scheduled"
                        r"(?: at (?:this|the) time)?\s*[.!]?\s*", sentence, re.I):
            revision._exclude(row, "no_schedule")
            continue
        # 同一物资名称不再单独产生邀请。只消解完全落入同类新对象的旧自指名词。
        if row.get("obj") == row.get("verb") and row.get("obj") and not row["support"]:
            for proposal in rows:
                obj = proposal.get("obj")
                if (proposal.get("operation") == "donate" and proposal.get("core") == row["core"]
                        and obj and obj[0] <= row["start"] < row["end"] <= obj[1]):
                    revision._exclude(row, "embedded_object")
                    break
