"""核实明确的申请窗口和公众参与邀请。只在原位置上标注。"""
import calendar
from datetime import date
import re

from . import participation as part
from .modern import _r10 as base


# 公开机构的通知常把星期和日历日并排写，也有不换行空格。
_MONTHS = "January February March April May June July August September October November December".split()
_WEEK = "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split()
_DATE = (r"(?:(?P<weekday>" + "|".join(_WEEK) + r"),?\s+)?(?P<month>" + "|".join(_MONTHS) +
         r")\s+(?P<day>\d{1,2})(?:st|nd|rd|th)?\b(?:,\s*(?P<year>\d{4})\b)?")
_HOUSEHOLD = (r"(?:you|residents?|evacuees?|households?|tenants?|homeowners?|renters?|workers?|"
              r"applicants?|property owners?|survivors?|families|self[- ]employed people)")
_CITY = r"(?:(?:Los Angeles|L\.?A\.?)(?: County)?)"
_IMPACT = r"(?:affected|impacted|displaced) by (?:the |California |local |January |recent )*(?:wildfires?|fires?|firestorms?)"
_GROUP = (_HOUSEHOLD + r"(?:(?:,\s+(?:and\s+)?|\s+and\s+)(?:" + _HOUSEHOLD + r"|business owners?))*")
CITY_IMPACT = re.compile(r"\b" + _CITY + r"\s+(?:" + _GROUP + r"|neighbors?)\s+" + _IMPACT + r"\b", re.I)
_ELIGIBLE = (r"(?:\s+(?:who (?:have )?(?:incurred|sustained|suffered) (?:damage or losses|damage|losses) from "
             r"(?:the )?(?:" + _CITY + r" )?(?:wild)?fires?|" + _IMPACT + r"))?")
_AVAILABLE = re.compile(
    r"""^\s*[“'"]*(?:(?:eligible|affected|displaced|impacted|local|all)\s+|""" + _CITY + r"\s+)*"
    r"(?P<reader>" + _GROUP + _ELIGIBLE + r")\s+(?:now\s+)?(?:have|has)\s+until\s+(?P<date>"
    + _DATE + r"),?\s+to\s+(?P<act>apply)\s+for\s+(?P<obj>(?:federal\s+)?(?:"
      r"FEMA\s+(?:(?:individual|disaster)\s+)?assistance(?:\s+and\s+(?:small business administration|SBA)"
      r"\s+assistance)?|FEMA\s+and\s+SBA\s+disaster\s+assistance|"
      r"disaster unemployment assistance|(?:household|housing|rental|disaster|emergency)\s+"
      r"(?:relief\s+)?(?:assistance|grants?)))\b", re.I)
_SCHEDULED = re.compile(
    r"""^\s*[“'"]*(?:beginning|starting|effective)\s+(?P<date>""" + _DATE + r"),?\s+"
    r"(?P<reader>(?:(?:eligible|affected|displaced|impacted)\s+)+" + _GROUP + _ELIGIBLE + r")\s+"
    r"will\s+be\s+able\s+to\s+(?P<act>apply)\s+for\s+(?P<obj>(?:household\s+relief\s+)?"
    r"grants?(?=\s+(?:ranging|of|for|up to)\s+)|FEMA\s+(?:(?:individual|disaster)\s+)?assistance)\b", re.I)


def date_problem(month, day, year, weekday):
    """无年份时只查月日是否可能。有完整日期才核验星期，绝不补入今天的年份。"""
    number = _MONTHS.index(month.title()) + 1
    if not year:
        return not 1 <= int(day) <= calendar.monthrange(2000, number)[1]
    try:
        full = date(int(year), number, int(day))
    except ValueError:
        return True
    return bool(weekday and _WEEK[full.weekday()] != weekday.title())


def applications(s):
    for pattern, mode in ((_AVAILABLE, "deadline"), (_SCHEDULED, "opening")):
        m = pattern.search(s)
        if not m:
            continue
        obj = m["obj"].lower()
        multiple = bool(re.search(r"\band\b", obj))
        core = None
        if "unemployment" in obj:
            core = "K-R06-05"
        elif "fema" in obj and not multiple:
            core = "K-R06-01"
        elif "household relief" in obj:
            core = "K-R06-07"
        # 成立的是申请选项。若共用一个动词，留待全文核实项目拆分，不推出已批准。
        result = dict(operation="application_window", core=core, start=m.start("act"), end=m.end("obj"),
                      verb=m.span("act"), obj=m.span("obj"), cue=m.span(), context=m.span("reader"),
                      direction="do", window=(mode, *m.span("date")))
        if multiple:
            result["review_fields"] = ["program_split"]
        if not core:
            result.setdefault("review_fields", []).append("topic")
        if date_problem(m["month"], m["day"], m["year"], m["weekday"]):
            result["risk"] = True
            result.setdefault("review_fields", []).append("date")
        yield result


# 句首志愿活动专名和个人携带物资需与参与邀请区分。
_EVENT_NAME = re.compile(
    r"\bvolunteer\s+(?:day|week|month|event|program|project|drive|campaign)\s+"
    r"(?:is|was|has|had|ends?|begins?|reminds?|offers?|brings?|provides?|marks?|draws?|attracts?)\b", re.I)
_GOODS = re.compile(r"(?:bring(?:ing)?|send(?:ing)?|drop off|give|giving)\b", re.I)
_COLLECTION = re.compile(
    r"\b(?:donat\w*|relief (?:drive|center|fund)|collection (?:site|center|drive|point)|"
    r"drop[- ]off (?:site|location)|giv(?:e|ing) (?:blood|money|cash|funds)|food (?:bank|pantry)|charity|volunteers?|"
    r"(?:for|to) (?:those affected|(?:affected |displaced |evacuated )?(?:survivors|evacuees|victims)))\b", re.I)
_JOIN = re.compile(
    part._START + r"(?:(?:if you (?:have(?:n.t| not) already|would like to help|can)),\s*(?:please\s+)?)?"
    r"(?P<lead>join|support)\s+us\s+by\s+(?P<act>donating|volunteering|giving blood|making a donation)\b", re.I)
_FIND = re.compile(
    r"(?:(?<=\band)|^)\s*to\s+(?P<act>(?P<verb>find)\s+(?P<obj>volunteer opportunities))"
    r"(?:\s+and ways to help)?,\s*(?:please\s+)?(?P<route>visit|join|go to)\s+"
    r"(?P<portal>(?:https?://)?[\w.-]+\.(?:gov|org|net|com|edu)\b(?:/[\w/-]*)?)", re.I)
_PAIR = re.compile(
    part._START + r"to\s+(?P<first>donate|volunteer)(?:,\s*|\s+(?:or|and)\s+)"
    r"(?P<second>donate|volunteer)(?:,\s*(?:or|and)\s+learn more(?: about [^,;.!?]+)?)?,"
    r"\s*(?:please\s+)?(?P<route>visit|contact|call|go to)\s+"
    r"(?P<portal>(?:https?://)?[\w.-]+\.(?:gov|org|net|com|edu)\b(?:/[\w/-]*)?|[\d(). +\-]*\d)", re.I)
_COORD = re.compile(
    part._START + r"(?P<first>donate|volunteer)(?:\s+(?:to|for|at|with)\s+"
    r"(?:(?!(?:and|but|or|who|that|if|unless|without|rather|instead|cannot|not|never)\b)[\w’'-]+\s+)+|\s+)"
    r"(?:and|or)\s+(?P<second>donate|volunteer)(?=\s*[.!]?\s*$)", re.I)


def _invitation(m, name, route=False):
    start, end = m.span(name)
    serve = m[name].casefold().startswith("volunteer") or name == "act" and route
    signal = "find_volunteering" if serve and name == "act" and route else "volunteer" if serve else "donate"
    out = dict(operation=signal, core=part.SERVE if serve else part.GIVE,
               start=start, end=end, cue=m.span(), direction="do", verb=(start, end), obj=None)
    if route:
        out.update(route_verb=m.span("route"), route_target=m.span("portal"))
        if signal == "find_volunteering":
            out.update(verb=m.span("verb"), obj=m.span("obj"))
    return out


def invitations(s):
    for m in _JOIN.finditer(s):
        yield dict(_invitation(m, "act"), lead_verb=m.span("lead"))
    for m in _FIND.finditer(s):
        yield _invitation(m, "act", True)
    for rx in (_PAIR, _COORD):
        for m in rx.finditer(s):
            if m["first"].lower() == m["second"].lower():
                continue
            if rx is _PAIR:
                yield _invitation(m, "first", True)
            yield _invitation(m, "second", rx is _PAIR)


_ALTERNATIVE = re.compile(
    r"^(?:and\s+)?if you (?:can.t|cannot|are unable to) "
    r"(?:help (?:with|w/) adoption|adopt(?: a pet)?|donate|volunteer|attend),\s+"
    r"(?P<main>(?:perhaps\s+)?you (?:can|may|could) (?:also |still |instead )*)$", re.I)


def filter_public(s, p):
    text = s[p["start"]:p["end"]]
    alternative = _ALTERNATIVE.match(s[:p["start"]])
    if alternative and p["direction"] == "do":
        # 前件不能做某事，不等于后件建议读者不要做另一件事。
        rest = s[alternative.start("main"):]
        p["risk"] = bool(part._REVIEW.search(rest) or part._PAST.search(rest))
        p["main_clause"] = alternative.start("main")
    if _EVENT_NAME.match(s, p["start"]):
        return False
    if _GOODS.match(text) and not _COLLECTION.search(s):
        if re.search(r"\b(?:eat(?:ing)?|sealed container|food safety|for yourself|for your own)\b", s, re.I):
            return False
        p["pending"] = True
        p["review_fields"] = ["donation_purpose"]
    return True


_NUMBER = re.compile(r"\s+(?:immediately\s+)?at\s+(?P<number>" + base.PHONE + r")", re.I)


def proposals(s, base_proposals):
    for role, p in base_proposals:
        # 同一电话可用专线名称和其后紧接的号码表示，二者共同支持同一联系动作。
        if p["operation"] in {"fema_contact", "fire_debris_contact"}:
            bound = _NUMBER.match(s, p["end"])
            if bound:
                p["route_target"] = bound.span("number")
        if role != "P" or filter_public(s, p):
            yield role, p
    for p in applications(s):
        yield "A", p
    for p in invitations(s):
        p["risk"] = bool(part._REVIEW.search(s) or part._PAST.search(s))
        yield "P", p
