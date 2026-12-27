"""R11-E.3。保留 E.2 的词表和历史结果，只改变可解释的具体关系。"""
from collections import defaultdict
from copy import deepcopy
from itertools import chain
import json
import re

from . import boundaries, measures, modern, participation, relations, services

PUBLIC = {"K-PUB1-01": "donate", "K-PUB2-01": "volunteer", "K-PUB3-01": "participate"}
_CHANGE = ("kind", "rule", "core", "start", "end", "direction", "frame", "patterns", "step",
           "verb", "obj", "clause", "support", "entries", "risks", "review_fields")
_WEAK = {"quoted", "route"}
_STRONG = {"imperative", "named", "request", "passive", "generic", "advice", "nominal"}
_BARE = re.compile(
    r"""^\W*(?:please\s+)?(?:stay safe|be careful|be safe|stay alert|stay informed|"""
    r"""protect yourself|seek help|get help|find help|be prepared)\W*$""", re.I)


_BROAD_APPEAL = re.compile(
    r"\b(?:other disasters?|disasters? (?:like|across|around)|countless other crises|"
    r"national blood supply|people across the country|across the nation|around the world)\b", re.I)


def _hold(row, why, possibilities):
    row.update(kind="U", rule="U." + why, possible=sorted(possibilities), step=None)


def _check_previous(row, text, sentence, engine, lexicon):
    """复核旧判定。弱线索进入相应受众的复读列，不把公众疑点送去改变居民分母。"""
    a, b = row["clause"]
    clause = text[a:b]
    if row["kind"] == "P":
        kind, reason = participation.unbound(clause, sentence)
        if kind == "U":
            _hold(row, reason, {"P"})
        else:
            row.update(kind=kind, rule=kind + "." + reason, step=None)
        return
    if row["kind"] == "S":
        services.audit(text, row, engine.ROLE + "|" + engine.base.AUD)
        return
    if row["kind"] == "X" and row["rule"] == "R.unlinked" and re.search(engine.ROLE, clause, re.I):
        # 没有接洽事项时只提示复读，不能根据号码或上文的机构名称自动改成申请。
        call = re.search(r"\b(call|dial)\s+(" + engine.base.PHONE + ")", clause, re.I)
        if call and relations.authority(clause[:call.start()]) and not participation.outreach_channel(sentence, clause):
            _hold(row, "contact_purpose", {"A"})
            row.update(verb=_span(a, call.span(1)), route_target=_span(a, call.span(2)))
        return
    if row["kind"] not in {"A", "U"} or row.get("prior") == "S":
        return
    if _BARE.fullmatch(clause):
        row.update(kind="X", rule="X.vague", step=None)
        return
    if row["core"] == "K-R01-01":
        if re.search(r"\b(?:go|goes|went|going) into effect\b", clause, re.I) and (
            "K-R01-01/p3" in row["patterns"] or not row.get("verb")
        ):
            row.update(kind="X", rule="X.effective_time", step=None)
            return
        if re.search(r"\b(?:might|may|could) be (?:asked|advised|told|ordered) to evacuate\b", clause, re.I):
            _hold(row, "prospective_advice", {"A"})
            return
    if row["kind"] != "A":
        return
    if engine.base.has(engine.base.REMOVED, clause) or re.search(
            r"\b(?:may not|cannot|unable to|no longer|not eligible|exempt from)\b", clause, re.I):
        _hold(row, "permission_scope", {"A"})
        return
    if row["frame"] == "F047" and not re.search(relations.INSURANCE, clause, re.I):
        # 只知索赔事项时不能从旧框架推定保险。先保留能确认的动作。
        if row["verb"] and row["obj"] and relations.authority(text[a:row["verb"][0]]):
            row.update(core=None, operation="claim", rule="A.claim", step=None,
                       related_core="K-R05-01", topic="pending",
                       review_fields=sorted(set(row.get("review_fields", [])) | {"topic"}))
            row["patterns"], row["frame"] = [], ""
        else:
            _hold(row, "claim_link", {"A"})
        return
    if row["core"] == "K-R04-02" and re.search(
            r"\bopt[- ]out (?:fire )?debris removal (?:permits? )?(?:hotline|help line|portal)\b", clause, re.I):
        row.update(kind="X", rule="X.program_name", step=None)
        return
    # 不能把捐助者的渠道顺延为居民自己的办理渠道。
    if participation.outreach_channel(sentence, clause):
        row.update(kind="X", rule="X.public_channel", step=None)
        return
    # 仅凭引号、网址和号码的位置不能证明说话对象及读者选项。先查带条件的明确指令。
    cues = engine.attrs(clause, lexicon)
    if re.search(r"\b(?:but|although|however|instead|rather than)\b", clause, re.I) and re.search(
        r"\b(?:do not|don.t|never|refrain from|avoid|should not|must not)\b", clause, re.I
    ):
        _hold(row, "direction_scope", {"A"})
    elif cues & _WEAK and not cues & _STRONG and not row["support"]:
        if not relations.addressed(clause, engine.ACTION):
            _hold(row, "speech_or_channel", {"A"})


def _span(offset, pair):
    return [offset + pair[0], offset + pair[1]] if pair is not None else None


def _proposals(sentence):
    for p in chain(relations.candidates(sentence), relations.joint(sentence)):
        yield "A", p
    for p in participation.offers(sentence):
        main = (p["start"], p["end"])
        p["operation"] = "find_volunteering" if p.get("route_verb") else PUBLIC[p["core"]]
        p.setdefault("verb", None if p["nominal"] else main)
        p.setdefault("obj", main if p["nominal"] else None)
        yield "P", p
    for p in services.offers(sentence):
        yield "S", p


def _unique(proposals):
    """同一主位置先合并风险。不同方向或任务的竞争证据只产生一条未决。"""
    groups = defaultdict(list)
    for k, p in proposals:
        groups[p["start"], p["end"]].append((k, p))
    for _, choices in sorted(groups.items()):
        # 优先用位置稳定的键排序。并列时不由词表的书写顺序裁决。
        k, head = min(choices, key=lambda item: json.dumps(item, sort_keys=True))
        p = head.copy()
        for name in ("risk", "pending", "audience_pending"):
            p[name] = any(q.get(name) for role, q in choices)
        identities = {(role, q["operation"], q["direction"]) for role, q in choices}
        if len(identities) > 1:
            p.update(alternatives=sorted(identities), risk=True)
            if len({item[2] for item in identities}) > 1:
                p["direction"] = "pending"
        yield k, p


def _decision(nominee, p, event, disputed):
    if disputed or p.get("risk"):
        return "U", "scope"
    if p.get("pending"):
        return "U", "object_link"
    if not event:
        return "U", "event"
    if p.get("audience_pending"):
        return "U", "audience"
    return nominee, p["operation"]


def _matching(rows, used, start, end, k, p):
    # 先收齐候选，再比较动宾和位置。并列对象、多解位置不按遍历顺序覆盖。
    offset = start - p["start"]
    verb = _span(offset, p.get("verb"))
    obj = _span(offset, p.get("obj"))
    matches = []
    for i, row in enumerate(rows):
        if i in used:
            continue
        a, b = row["clause"]
        if not a <= start < b:
            continue
        if row["kind"] in {"A", "S", "P"} and k != row["kind"]:
            continue
        if row.get("prior") == "S" and k != "S":
            continue
        verb_match = bool(verb and verb == row.get("verb"))
        obj_match = bool(obj and obj == row.get("obj"))
        core_match = row["core"] == (p["core"] or p.get("related_core"))
        overlap = row["start"] < end and start < row["end"]
        if not (verb_match or (overlap and (core_match or row["kind"] in {"R0", "X"}))):
            continue
        if row["kind"] == "A" and not (verb_match or (core_match and obj_match)):
            continue
        matches.append(((verb_match and obj_match, verb_match, obj_match, core_match, overlap), i))
    if not matches:
        return None
    matches.sort(reverse=True)
    best = tuple(i for score, i in matches if score == matches[0][0])
    return best[0] if len(best) == 1 else best


def _new_evidence(nominee, p, kind, why, offset, sentence, old):
    start, end = offset + p["start"], offset + p["end"]
    row = dict(start=start, end=end, kind=kind, core=p["core"], rule=kind + "." + why,
               operation=p["operation"], direction=p["direction"], step=None,
               verb=_span(offset, p["verb"]), obj=_span(offset, p["obj"]),
               cue=_span(offset, p["cue"]), context=_span(offset, p.get("context")),
               clause=[offset, offset + len(sentence)], support=[], patterns=[], frame="",
               access="", entries=[], risks=[], prior=None, prior_rule="",
               condition_cues=relations.conditions(sentence, offset))
    if old:
        for key in ("prior", "prior_rule", "e1_kind"):
            if key in old:
                row[key] = deepcopy(old[key])
        if old["core"] == row["core"]:
            row["frame"] = old.get("frame", "")
            row["patterns"] = deepcopy(old.get("patterns", []))
        if old["core"] == row["core"] and old["kind"] == kind:
            for key in ("support", "date_pending", "review_fields", "access", "entries", "risks"):
                if key in old:
                    row[key] = deepcopy(old[key])
        if (old["kind"], old["core"], old["direction"], old["start"], old["end"]) == (
            kind, row["core"], row["direction"], start, end
        ):
            row["step"] = old.get("step")
    if p.get("entry"):
        mode, a, b = p["entry"]
        services.combine(row, old, [mode, a+offset, b+offset])
    if kind == "U":
        row["possible"] = ["A", "P"] if p.get("audience_pending") else [nominee]
        if why == "audience":
            row["reader_confirmed"] = True
    for key in ("fee", "channel", "recipient", "topic", "related_core", "review_fields"):
        if key in p:
            if key == "review_fields":
                row[key] = sorted(set(row.get(key, [])) | set(p[key]))
            else:
                row[key] = p[key]
    if p.get("alternatives"):
        row["alternatives"] = [list(v) for v in p["alternatives"]]
        row["possible"] = sorted(set(row.get("possible", [])) | {v[0] for v in p["alternatives"]})
        row["core"] = None
        row["frame"], row["patterns"] = "", []
    if "issues" in p:
        row["issues"] = [_span(offset, item) for item in p["issues"]]
    for key in ("against_span", "recipient_span", "route_verb", "route_target"):
        if p.get(key):
            row[key] = _span(offset, p[key])
    return row


_RETRACTED = {"N1.next", "1f.corrected", "1f.block", "1f.revoked", "1f.waived"}
_CONFLICT = {"1f.closed", "1f.capacity", "1f.unavailable", "1f.expired", "1f.past",
             "1f.plan", "1f.denied", "1f.proposed", "N1", "R.conflict", "R.denial",
             "R.history", "R.counterfactual", "R.wrong_target", "R.nonresident", "R.time_check"}


def _prior_veto(rows, p, offset):
    """同一动作的撤回与免除不能被本句匹配覆盖。关系可能相同才产生冲突。"""
    verb = _span(offset, p["verb"])
    lo, hi = p["start"] + offset, p["end"] + offset
    conflict = False
    for old in rows:
        if old["kind"] not in {"X", "U"}:
            continue
        labels = {old["rule"], old.get("prior_rule")}
        same = verb and verb == old.get("verb")
        linked = (old["start"] < hi and lo < old["end"]
                  and (old["core"] == p["core"] or old["core"] in {None, "OTHER"}))
        if same and labels & _RETRACTED and old["kind"] == "X":
            return "exclude"
        if (same or linked) and labels & (_RETRACTED | _CONFLICT):
            conflict = True
    return "review" if conflict else ""


def _audit_sentence(text, span, original, current, event, engine, lexicon, mixed=False, revision=None):
    a, b = span
    sentence = text[a:b]
    scoped = event and not engine.base.has(engine.base.OTHER + "|" + engine.base.FUTURE, sentence)
    disputed = relations.dispute(sentence) or bool(engine.CUES["offtopic"].search(sentence))
    used, extra = set(), []
    proposals = revision.candidates(sentence) if revision else _proposals(sentence)
    for k, p in _unique(proposals):
        start, end = p["start"] + a, p["end"] + a
        if revision:
            i, veto, prior = revision.links.bind(original, used, k, p, a)
        else:
            veto = _prior_veto(original, p, a)
            i = _matching(original, used, start, end, k, p)
        if veto == "exclude":
            continue
        if isinstance(i, tuple):
            proposed = revision.tie_roles(k, p) if hasattr(revision, "tie_roles") else {k}
            for idx in i:
                roles = revision.links.retained_roles(original[idx]) if revision else measures.possible(original[idx])
                _hold(current[idx], "anchor", proposed | roles)
                current[idx]["candidate_span"] = [start, end]
                used.add(idx)
            continue
        old = original[i] if i is not None else None
        related = scoped
        if mixed and k == "P" and not engine.base.has(engine.base.LOCAL, sentence):
            related = False
        question = k == "P" and participation.invitation_question(sentence, p)
        if revision and p.get("main_clause") is not None:
            main = sentence[p["main_clause"]:]
            conflict = relations.dispute(main) or bool(engine.CUES["offtopic"].search(sentence))
        elif question:
            conflict = relations.dispute(sentence.rstrip("?？")) or bool(engine.CUES["offtopic"].search(sentence))
        else:
            conflict = disputed
        kind, why = _decision(k, p, related, conflict)
        if (revision and not related and why == "object_link"
                and "donation_purpose" in p.get("review_fields", [])):
            # 行为用途与事件都不明。记录两个疑点，先核对是否确属本次火灾。
            why = "event"
        if veto == "review":
            kind, why = "U", "prior_scope"
        row = _new_evidence(k, p, kind, why, a, sentence, old)
        if revision:
            revision.links.reconcile(row, old, [original[j] for j in prior], veto)
        elif veto and old:
            row["support"] = deepcopy(old["support"])
        if k == "S":
            services.audit(text, row, engine.ROLE + "|" + engine.base.AUD)
        if revision:
            revision.annotate(row, p, a, old)
        if old and old["rule"] == "A.complaint_issue" and p["operation"] == "complaint":
            row["issue"] = deepcopy(old.get("issue"))
            if kind == "A":
                row["start"], row["end"] = old["start"], old["end"]
        if i is None:
            extra.append(row)
        else:
            used.add(i)
            current[i] = row
    for i, row in enumerate(current):
        if i not in used:
            _check_previous(row, text, sentence, engine, lexicon)
    relations.qualify(sentence, a, current + extra)
    if revision:
        revision.review(text, sentence, a, current + extra)
    return extra


def _units(text, engine):
    # 分号两侧分开检查否定与效期。逗号、and、or 仍留在原句，便于核对条件和共同主语。
    for a, b in engine.base.sentences(text):
        start, end = a, a
        if ";" in text[a:b]:
            for i, j in engine.base.parts(text[a:b]):
                if end > start and ";" in text[end:a+i]:
                    yield start, end
                    start = a+i
                end = a+j
        yield start, b


def refine(text, baseline, *, revision=None):
    """从原版的副本开始。同篇比较时每行保留原下标，新增证据没有原下标。"""
    engine, lexicon = modern.review_context()
    event = engine.base.has(engine.base.LOCAL, text) and engine.base.has(engine.base.FIRE, text)
    if revision and revision.options.CITY_IMPACT.search(text):
        event = True
    mixed = bool(_BROAD_APPEAL.search(text))
    if hasattr(revision, "mixed_public"):
        mixed = mixed or revision.mixed_public(text)
    original = baseline["trail"]
    rows, extra = deepcopy(original), []
    cursor = 0
    for span in _units(text, engine):
        begin = cursor
        while cursor < len(rows) and rows[cursor]["clause"][0] < span[1]:
            if not span[0] <= rows[cursor]["clause"][0] < rows[cursor]["clause"][1] <= span[1]:
                raise ValueError("基准分句超界")
            cursor += 1
        current = rows[begin:cursor]
        extra.extend(_audit_sentence(text, span, original[begin:cursor], current, event, engine, lexicon, mixed, revision))
        rows[begin:cursor] = current
    if cursor != len(rows):
        raise ValueError("基准轨迹未用完")
    # E.3.8 的并列求助需要同时核对分号两侧的旧判，不能从被撤回的首项继承受众。
    if hasattr(revision, "review_group"):
        revision.review_group(text, rows + extra)
    for i, (old, row) in enumerate(zip(original, rows)):
        if row != old:
            row["e2"] = {k: deepcopy(old.get(k)) for k in _CHANGE}
        row["e2_index"] = i
    for row in extra:
        row["e2_index"] = None
    rows = sorted(rows + extra, key=lambda r: (r["start"], r["end"]))
    for row in rows:
        if row["kind"] == "S":
            row["deadline_only"] = measures.deadline_only(row)
        if row["kind"] == "U":
            row["possible"] = sorted(measures.possible(row))
    return measures.summarize(rows, baseline)


def analyze(text, *, revision=None):
    return refine(text, boundaries.analyze(text), revision=revision)
