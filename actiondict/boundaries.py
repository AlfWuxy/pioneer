"""R11-E.2。许可或建议与办理渠道分开。对服务独立核查可用地址、日期归属和有效期。"""
from copy import deepcopy
from functools import lru_cache
import re

from . import modern

DATE_RISKS = frozenset({"time_link", "deadline_link", "multiple_deadlines", "date_owner"})
EXPIRY_RISKS = frozenset({"state_past", "state_uncertain", "expiry_possible"})
MISSING = "pending"
COMPLAINT_RULE = "K-R05-05/p5"


def complaint_policy(*, resident, directed, fire_loss_issue, recipient_missing):
    """这是对已经确认的条件作出的决定，不能用一个保险词补齐前三个条件。"""
    if all(x is True for x in (resident, directed, fire_loss_issue, recipient_missing)):
        return {"kind": "A", "topic": MISSING, "recipient": MISSING}
    return None


def service_policy(kind, risks, *, place_independent):
    """只有日期归属有疑问且另有独立地点时保留 S。其他全局歧义不能由地址消除。"""
    concerns = set(risks)
    if not concerns:
        return kind, []
    if concerns & EXPIRY_RISKS:
        return "U", ["service_status"]
    if concerns <= DATE_RISKS:
        return ("S" if place_independent is True else "U"), ["date"]
    return "U", ["service_link"]


@lru_cache(maxsize=1)
def _complaint_form():
    engine, lexicon = modern.review_context()
    verbs = "|".join(re.escape(v) for v in lexicon.rules[COMPLAINT_RULE]["verbs"])
    # 直接寻找同一分句中被明确表述的投诉与火灾损失事项。缺失受理方不填入保险机构。
    return re.compile(
        r"\b(?P<verb>" + verbs + r")\s+(?:(?:a|the|your|their)\s+)?(?:formal\s+)?"
        r"(?P<object>complaints?)\s+(?:about|over|regarding|concerning|for|related to|on)\s+"
        r"(?:(?:their|the|your|a|an|unpaid|denied|property|home|insurance|wildfire-related)\s+)*"
        r"(?P<issue>(?:wild)?fire[- ](?:related[- ])?(?:property |home )?(?:loss(?:es)?|damage|claims?)"
        r"|(?:loss(?:es)?|damage|claims?)\s+(?:from|due to|caused by|after|in)\s+(?:the )?(?:wild)?fires?)\b",
        re.I,
    )


def _complaint(text, row):
    engine, lexicon = modern.review_context()
    a, b = row["clause"]
    raw = text[a:b]
    if row["kind"] in {"P", "S", "R0"} or row["direction"] == "avoid":
        return None
    hit = _complaint_form().search(raw)
    if not hit:
        return None
    s = engine.base.clean(raw)
    cues = engine.attrs(s, lexicon)
    if cues & {"expired", "uncertain", "other", "offtopic", "past", "institution"}:
        return None
    if re.search(r"[?？]|\b(?:not|never|cannot|no longer|whether|false|rumors?|denied that)\b", s):
        return None
    if row["kind"] == "X" and row["prior_rule"] not in {"3a", "1f", "U5", "U.lexical"}:
        return None
    # 缺少动词角色绑定时只保留原判。没有明示接收方的投诉不能由邻近的单位名称确定主题。
    lead = s[:hit.start()].rstrip()
    named = re.search(engine.ROLE + r"\s+(?:(?:now|also|still)\s+)?" + engine.MOD +
                      r"(?:\s+(?:now|also|still))?$", lead)
    requested = re.search(engine.ADVICE + r"\s+(?:the |all |affected |displaced )*" + engine.ROLE +
                          r"\s+to$", lead)
    direct = "imperative" in cues and bool(re.fullmatch(r"""[\s“"'•]*(?:please|also|now|first|then)?""", lead))
    recipient = re.search(r"\b(?:with|to|via|through|at|using)\b", s[hit.end():]) or "route" in cues
    decision = complaint_policy(resident=bool(named or requested or direct),
                                directed=bool(named or requested or direct),
                                fire_loss_issue=True, recipient_missing=not recipient)
    if decision is None:
        return None
    return {**decision, "start": a + hit.start(), "end": a + hit.end(),
            "verb": [a + z for z in hit.span("verb")], "obj": [a + z for z in hit.span("object")],
            "issue": [a + z for z in hit.span("issue")], "review_fields": ["topic", "recipient"],
            "core": None, "rule": "A.complaint_issue", "direction": "do",
            "frame": "", "patterns": [COMPLAINT_RULE], "step": None}


_DATE_OTHER = re.compile(
    r"\b(?:deadline|cutoff|last day|closing date)\s+(?:(?:is|was|will be|falls on|has been set for)"
    r"\s+[^.!?;]+?\s+)?for\s+(?!(?:this|that|the same)\b)", re.I)
_EXPIRED = re.compile(
    r"\b(?:(?:deadline|cutoff|offer|window|service|program|registration|applications?)\s+"
    r"(?:may|might|could|possibly|possibly has|appears to)\s+(?:already |have |be |been )*"
    r"(?:closed|expired|passed|ended)|(?:possibly|potentially)\s+(?:expired|closed))\b", re.I)


def _service(text, row):
    risks = set(row["risks"])
    a, b = row["clause"]
    # 地址只在本分句与服务本体共同出现才作为可独立使用的候选。跨句地址不自动消除疑点。
    address = any(k == "place" and a <= x < y <= b for k, x, y in row["entries"])
    for u, v in row["support"]:
        if _DATE_OTHER.search(text[u:v]):
            risks.add("date_owner")
    if any(_EXPIRED.search(text[u:v]) for u, v in [row["clause"], *row["support"]]):
        risks.add("expiry_possible")
    kind, pending = service_policy(row["kind"], risks, place_independent=address)
    if not pending:
        return
    row.update(kind=kind, review_fields=pending, risks=sorted(risks))
    if "date" in pending:
        row["date_pending"] = [p for p in row["entries"] if p[0] in {"deadline", "time"}]
        row["entries"] = [p for p in row["entries"] if p[0] not in {"deadline", "time"}]
        row["access"] = "|".join(sorted({p[0] for p in row["entries"]}))
    if kind != row["e1_kind"]:
        row["rule"] = "S.independent_place" if kind == "S" else "U.service_review"
        row["step"] = None


def summarize(rows, baseline):
    """将可能改变的居民提名和原有的步骤归并分开。步骤归并失去依据时返回空值。"""
    labels = {r["kind"] for r in rows}
    actions = [r for r in rows if r["kind"] in {"A", "S"}]
    status = "Yes" if actions else "Check" if "U" in labels else "No"
    return dict(status=status, primary=int(bool(actions)), explicit=int("A" in labels),
                service=int("S" in labels), public=int("P" in labels), uncertain=int("U" in labels),
                n_actions=len(actions),
                n_steps=None if any(not r.get("step") for r in actions) else len({r["step"] for r in actions}),
                e1_status=baseline["status"], pending_details=sum(bool(r.get("review_fields")) for r in rows),
                trail=rows)


def refine(text, baseline):
    """在独立副本上应用 E.2，不改 E.1。每个改判保留原主位置、原规则和原类别。"""
    rows = deepcopy(baseline["trail"])
    used = set()
    for r in rows:
        r["e1_kind"] = r["kind"]
        if r["prior"] == "S":
            _service(text, r)
        elif r["kind"] in {"A", "X", "U"}:
            if any(_DATE_OTHER.search(text[u:v]) for u, v in r["support"]) and r["kind"] == "A":
                r["review_fields"] = ["date"]
            if "complaint" not in text[slice(*r["clause"])].lower():
                continue
            evidence = _complaint(text, r)
            if evidence is None or (evidence["start"], evidence["end"]) in used:
                continue
            # 不让同一分句的另一项行动被投诉覆盖。
            if r["kind"] == "A" and r["verb"] and r["verb"][0] != evidence["verb"][0]:
                continue
            used.add((evidence["start"], evidence["end"]))
            r.update(evidence)
    for old, r in zip(baseline["trail"], rows):
        if old["rule"] != r["rule"] or old["kind"] != r["kind"]:
            r["e1_rule"], r["e1_core"] = old["rule"], old["core"]
            r["e1_span"] = [old["start"], old["end"]]
    return summarize(rows, baseline)


def analyze(text):
    return refine(text, modern.analyze(text, "R11-E.1"))
