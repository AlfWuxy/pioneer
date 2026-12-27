"""核对服务、受益人、入口及效力。不把服务强行解释为申请。"""
from copy import deepcopy
import re

from . import boundaries
from .modern import _r10 as base

_WEEKDAY = r"(?:Mon|Tues|Wednes|Thurs|Fri|Satur|Sun)day"
_CLOCK = r"\d{1,2}(?::\d{2})?\s*[ap]\.?m\.?"
_HOURS = re.compile(
    r"\b(?:hours|open|operates?|available|daily|weekdays)\b[^;.!?]*?\b"
    + _WEEKDAY + r"\s+(?:to|through|[-–])\s+" + _WEEKDAY
    + r"(?:[,\s]*(?:from )?" + _CLOCK + r"\s*(?:to|[-–])\s*" + _CLOCK + r")?", re.I)
_PARTNER = re.compile(r"\b(?:in partnership|in collaboration|in cooperation) with\b", re.I)


def _compile(expression):
    # 接受行内的不同空格，不改动字符位置。
    return re.compile(expression.replace(" ", r"[^\S\r\n]+"), re.I)


_COUNSEL = _compile(
    r"\b(?P<who>if you(?:['’]re| are) experiencing (?:emotional distress|a crisis|distress)),\s*"
    r"(?P<service>crisis counsel[l]?ing|mental health counsel[l]?ing) is (?:now |still )?available "
    r"(?P<place>at (?:the )?(?:disaster recovery centers?|family assistance centers?) in "
    r"(?-i:[A-Z][A-Za-z-]+(?: [A-Z][A-Za-z-]+)*(?: and [A-Z][A-Za-z-]+(?: [A-Z][A-Za-z-]+)*)?))\b")
_PANTRY = _compile(
    r"\b(?:is|are) (?:now |still )?offering (?P<service>(?:free )?pet food (?:and supply )?pickup) "
    r"to (?P<who>(?:affected|displaced|evacuated) pet owners?)(?: in the community| at the shelter)? "
    r"(?P<time>(?:daily )?from " + _CLOCK + r" to " + _CLOCK + r")")


def offers(s):
    for rx, key, core, mode in (
        (_COUNSEL, "counseling", "K-R10-01", "place"),
        (_PANTRY, "pet_pickup", "K-R14-01", "time"),
    ):
        for m in rx.finditer(s):
            yield dict(operation=key, core=core, start=m.start("service"), end=m.end("service"),
                       verb=None, obj=m.span("service"), cue=m.span(), context=m.span("who"),
                       direction="do", entry=(mode, *m.span(mode)))


def combine(row, old, entry):
    """新入口不抹掉原服务的待核项，也不替未经核对的旧服务解除疑点。"""
    old = old or {}
    if old.get("kind") == "S" or old.get("prior") == "S" or old.get("risks"):
        for key in ("support", "entries", "review_fields", "date_pending", "risks"):
            if key in old:
                row[key] = deepcopy(old[key])
        if old["kind"] == "U":
            row.update(kind="U", rule="U.service_binding", possible=["S"])
    entries = {tuple(v) for v in row["entries"]} | {tuple(entry)}
    pending = {tuple(v) for v in row.get("date_pending", [])}
    row["entries"] = [list(v) for v in sorted(entries - pending)]
    row["access"] = "|".join(sorted({v[0] for v in row["entries"]}))


def audit(text, row, audience):
    """保留指向唯一的入口，按入口所属片段核查营业时间、合作机构和邮箱。"""
    a, b = row["clause"]
    raw = text[a:b]
    positions = set()
    risks = set(row.get("risks", []))
    before = [row["clause"], *row["support"]]
    changed = False
    for mode, x, y in row["entries"]:
        region = next(((u,v) for u,v in before if u <= x < y <= v), None)
        if not region:
            risks.add("entry_unlocated")
            continue
        u, v = region
        section = text[u:v]
        if mode == "place" and _PARTNER.search(text[x:y]):
            changed = True
            continue
        if mode == "website" and any(u + m.start() <= x < y <= u + m.end()
                                     for m in re.finditer(base.EMAIL, section, re.I)):
            changed = True
            continue
        if mode == "deadline" and any(u + m.start() <= x < y <= u + m.end()
                                      for m in _HOURS.finditer(section)):
            mode = "time"
            changed = True
        positions.add((mode, x, y))
    if not positions:
        risks.add("missing_entry")
    if not re.search(audience, raw, re.I):
        for u, v in row["support"]:
            if v < a and re.search(r"\n\s*\n", text[v:a]) and re.search(audience, text[u:v], re.I):
                risks.add("list_boundary")
    if any(boundaries._EXPIRED.search(text[u:v]) for u, v in before):
        risks.add("expiry_possible")
    if not changed and not risks and not row.get("date_pending"):
        return
    place = any(t == "place" and a <= x < y <= b for t, x, y in positions)
    kind, pending = boundaries.service_policy("S", risks, place_independent=place)
    # 对已经待核的服务，只补充已找到的入口。效力或归属仍由全文复读决定。
    if row["kind"] == "U" or kind == "U":
        row.update(kind="U", rule="U.service_binding", possible=["S"], step=None)
    elif changed:
        row["rule"] = "S.service_binding"
    if "date" in pending or row.get("date_pending"):
        dates = {tuple(v) for v in row.get("date_pending", [])}
        if "date" in pending:
            dates.update(p for p in positions if p[0] in {"deadline", "time"})
        row["date_pending"] = [list(p) for p in sorted(dates)]
        positions -= dates
    row.update(entries=[list(p) for p in sorted(positions)], risks=sorted(risks),
               access="|".join(sorted({p[0] for p in positions})),
               review_fields=sorted(set(pending) | set(row.get("review_fields", []))))
