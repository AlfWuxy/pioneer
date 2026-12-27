"""E.3.7。分清读者的可用时段、按人群限定的期限和机构响应时间。"""
import re

from . import guidance as g, measures, options, relations
from .modern import _r10 as base


# 复用既有日历检查。两个时间和两组对象都须能在旧记录与同一新构式中逐一定位。
_GROUP = r"renters|tenants|homeowners|home owners"
_PAIRS = re.compile(
    r"^(?P<name>FEMA (?:Individual|Rental) Assistance) for (?P<who>(?:2025 )?(?:wild)?fire survivors) "
    r"has been extended (?P<a>(?:through|until) [^;]+?),? for (?P<one>" + _GROUP + r")"
    r",? and (?P<b>(?:through|until) [^;]+?),? for (?P<two>" + _GROUP + r")\.?$", re.I)
_DATE = re.compile(r"(?:through|until) " + options._DATE, re.I | re.ASCII)
_SUPPLIES = re.compile(
    r"^(?:(?:the )?(?-i:[A-Z][\w’'-]* )+)(?:is|are) (?:now )?offering "
    r"(?P<name>(?:free )?(?:clothing, )?(?:water and food|food and water|food)) for "
    r"(?P<who>(?:wild)?fire (?:victims|survivors|evacuees)) (?P<when>this weekend)\.?$", re.I)
_CLOCK = r"(?:1[0-2]|0?[1-9])(?::[0-5]\d)?[ \t]*[ap]\.?m\.?"
_WASH = re.compile(
    r"^(?-i:[A-Z][\w’'-]* )+(?P<provider>Laundry) will help (?P<who>those who lost their homes in the "
    r"(?:Eaton|Palisades|Los Angeles|LA) (?:Wild)?Fires?) do (?P<name>(?:up to )?"
    r"(?:[1-9][0-9]*|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve) "
    r"(?:regular )?loads of laundry) for free,? (?P<when>every (?:" + "|".join(options._WEEK) +
    r")(?P<part> morning| afternoon| evening)?,? from (?P<begin>" + _CLOCK + r")\s*(?:to|–|—|-)\s*"
    r"(?P<end>" + _CLOCK + r"))\.?$", re.I)


def _clock(s):
    tm = "".join(s.lower().split()).replace(".", "")
    hour, _, minute = tm[:-2].partition(":")
    return (int(hour) % 12 + 12 * (tm[-2] == "p")) * 60 + int(minute or 0)


def _role(group):
    return "renter" if group.lower() in ("renters", "tenants") else "owner"


def pair_limits(match, pending, offset):
    if _role(match["one"]) == _role(match["two"]):
        return []
    found = []
    for date, group in (("a", "one"), ("b", "two")):
        d = _DATE.fullmatch(match[date])
        if (not d or (d["year"] and int(d["year"]) < 2025)
                or options.date_problem(d["month"], d["day"], d["year"], d["weekday"])):
            return []
        entry = ["deadline", *g._span(offset, match.span(date))]
        found.append({"entry": entry, "beneficiary": g._span(offset, match.span(group))})
    return found if sorted(pending) == sorted(p["entry"] for p in found) else []


def resolve(text, row, unit):
    """只复核原来唯一障碍是时间连接的服务。时效、否定、方向和受益者疑点不在此处消除。"""
    if (row["kind"] != "U" or measures.possible(row) != {"S"} or row["direction"] != "do"
            or row["entries"] or row["support"] or row.get("alternatives") or row.get("operation")
            or row.get("condition_cues") or row.get("prior_rule") != "3d"):
        return
    a, b = row["clause"]
    if [a, b] != unit or g.modern.review_context()[0].CUES["offtopic"].search(text[a:b]):
        return
    raw = text[a:b]
    pending = row.get("date_pending", [])
    risks, notes = set(row["risks"]), set(row.get("review_fields", []))
    pair = []
    if (row["rule"] == "S.deadline" and row["core"] == "K-R06-01" and risks == {"multiple_deadlines"}
            and notes == {"date"} and (m := _PAIRS.fullmatch(raw))):
        pair = pair_limits(m, pending, a)
        if not pair:
            return
        entries = [p["entry"] for p in pair]
        operation, core = "assistance_extension", None
    elif (row["rule"] == "S.time_link" and row["core"] == "K-R06-06" and not (pending or risks or notes)
          and (m := _SUPPLIES.fullmatch(raw))):
        entries = [["time", *g._span(a, m.span("when"))]]
        operation, core = "weekend_supplies", row["core"]
    elif (row["rule"] == "S.entry" and row["core"] == "K-R06-08" and not pending
          and risks == {"missing_entry", "time_link"} and notes == {"service_link"}
          and (m := _WASH.fullmatch(raw))):
        part = (m["part"] or "").strip().lower()
        begin, end = _clock(m["begin"]), _clock(m["end"])
        if begin >= end or (part and (part == "morning") != (begin < 12 * 60)):
            return
        entries = [["time", *g._span(a, m.span("when"))]]
        operation, core = "laundry", None
    else:
        return
    # 不升级异地、跨项目、重叠对象或带撤回信号的旧时间。
    if (not base.has(base.LOCAL, text) or not base.has(base.FIRE, text)
            or base.has(base.OTHER + "|" + base.FUTURE, raw) or relations.dispute(raw)):
        return
    old = row.get("obj")
    bounds = g._span(a, m.span("provider" if operation == "laundry" else "name"))
    if not (old and old == [row["start"], row["end"]] and bounds[0] <= old[0] < old[1] <= bounds[1]):
        return
    obj = g._span(a, m.span("name"))
    row.update(kind="S", rule="S." + operation, operation=operation, core=core, step=None, frame="", patterns=[],
               start=obj[0], end=obj[1], obj=obj, verb=None, context=g._span(a, m.span("who")), cue=[a, b],
               entries=entries, access=entries[0][0], risks=[])
    for k in ("possible", "date_pending", "review_fields"):
        row.pop(k, None)
    if pair:
        row.update(beneficiary_limits=pair, related_core="K-R06-01")
    if operation == "laundry":
        row["fee"] = "free"


# 以下时长说明机构何时评估、回复或联系。读者须在多久内取件或提交，不属于这组。
_DELAY = r"within (?:\d+|an?|one|two|three|four|five|six|seven) (?:business |calendar )?(?:minutes?|hours?|days?|weeks?)"
_OFFER = re.compile(
    r"^(?:For (?:all )?those (?:affected|impacted|displaced) by (?:the )?(?:wild)?fires?, )?"
    r"(?P<name>[A-Z][\w’'-]*(?: [A-Z][\w’'-]*)*) (?P<center>Counsell?ing) Cent(?:er|re) is offering: "
    r"(?:[1-9][0-9]* )?(?:free )?(?:therapy|counsell?ing) sessions?, "
    r"(?:free|initial) (?:assessment|evaluation) (?P<interval>" + _DELAY + r")\b")
_REPLY = re.compile(
    r"\b(?:if your call goes to voicemail, they|the (?:center|office|agency)|an AJCC) (?:will |aim to )?"
    r"(?:respond|return (?:your )?calls?|call you back|contact you(?: with next steps)?)"
    r" (?P<interval>" + _DELAY + r")\b", re.I)


def response_times(raw, offset):
    # 服务清单中的评估与读者须申请、预约、完成的评估分开。
    if m := _OFFER.match(raw):
        yield ["assessment", *g._span(offset, m.span("interval"))]
    for m in _REPLY.finditer(raw):
        yield ["reply", *g._span(offset, m.span("interval"))]


# 只接续同一行的接听声明、回拨说明和完整电话。既不取机构简称的末词，也不接公共短号。
_CALLS = re.compile(
    r"[ \t]+(?P<name>[A-Z][\w’'-]*(?: [A-Z][\w’'-]*)*) answers calls live\.[ \t]+"
    r"(?P<reply>If your call goes to voicemail, they respond " + _DELAY + r"\.)[ \t]+"
    r"(?P<tel>(?P<base>" + base.PHONE + r")(?:[ \t]*(?:x|ext\.?)\d+)?)\.?[ \t]*(?=\r?\n|$)")


def local_phone(raw, text, end, obj):
    offer = _OFFER.match(raw)
    m = _CALLS.match(text, end)
    if (not offer or not m or offer["name"] != m["name"] or len(m["base"]) == 3
            or obj != g._span(end - len(raw), offer.span("center"))
            or re.search(r"[\r\n]|" + base.PHONE, raw)
            or re.search(r"\b(?:cent(?:er|re)|clinic|office|agency)\b", raw[offer.end():], re.I)):
        return None
    return (["phone", *m.span("tel")], [m.start("name"), m.end("tel")],
            list(response_times(m["reply"], m.start("reply"))))
