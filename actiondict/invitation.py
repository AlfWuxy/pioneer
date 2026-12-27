"""E.3.2 的并列动员。仅在完整的同一句构式中继承邀请，复读线索另列。"""
import re

from . import participation as part
from .modern import _r10 as base


HEADING = re.compile(r"\s*(?:donate|volunteer)(?:\s*[/|&]\s*(?:donate|volunteer))*\s*:?\s*", re.I)

# 列举物资不产生新的动词。完整列表必须由同一个明确的选项、请求或说明引导。
_SEP = r"(?:,\s*(?:(?:or|and)\s+)?|\s+(?:or|and)\s+)"
_ITEM = r"(?:cash|money|funds|food|non-food items|clothing|goods|items|supplies|blood|baby supplies)"
_OBJECT = _ITEM + r"(?:" + _SEP + _ITEM + r")*"
_ACTION = (r"(?:donate(?:\s+" + _OBJECT + r")?|volunteer(?:\s+your\s+time)?|"
           r"give\s+blood|provide\s+in-kind\s+donations)")
_LIST = _ACTION + r"(?:" + _SEP + _ACTION + r")*"
_ACT = re.compile(r"(?P<verb>donate|volunteer|give|provide)"
                  r"(?:\s+(?P<object>" + _OBJECT + r"|your\s+time|in-kind\s+donations))?", re.I)
_SITE = r"(?:https?://)?[\w.-]+\.(?:org|gov|edu|com|net)\b(?:/[\w/-]*)?"
_URL = re.compile(_SITE, re.I)
_STOP = r"\s*[.!]?\s*$"
_CAN = re.compile(part._START + r"(?:(?P<ifpart>if you would like to help),?\s+)?you can\s+"
                  r"(?P<actions>" + _LIST + r")" + _STOP, re.I)
_DETAIL = re.compile(
    part._START + r"(?P<ifpart>if you would like to\s+(?P<actions>" + _LIST + r")),\s*(?:please\s+)?"
    r"(?:more information can be found here\s*:\s*(?P<sites>" + _SITE + r"(?:" + _SEP + _SITE + r")*)"
    r"|(?P<use>use)\s+(?P<form>the form (?:above|below)))" + _STOP, re.I)
_ONLY = re.compile(
    part._START + r"(?P<only>only)\s+(?P<verb>donate)\s+(?P<object>items|goods|clothing|supplies)\s+"
    r"(?P<limit>that are (?:new|unused|unopened|in good condition|good as new)"
    r"(?: or (?:unused|unopened|in good condition|good as new))?)" + _STOP, re.I)
# 仅受理状态明确且有捐助方式、收集地点或明示用途。日常职能和过去收到了捐赠不在内。
_ORG = r"(?:(?:the\s+)?(?:American\s+)?(?:Red Cross|Food Bank|Salvation Army))"
_GIFT = r"(?:(?:financial|food|monetary|clothing)\s+)?donations"
_OPEN = re.compile(
    part._START + r"(?P<org>" + _ORG + r")\s+is\s+(?:now\s+|still\s+)?accepting\s+"
    r"(?P<object>" + _GIFT + r"(?:\s+and\s+" + _GIFT + r")*)\s+"
    r"(?P<method>online\b" + _STOP + r"|at\s+(?:(?:our|their|the)\s+)*"
    r"(?:(?:two|\d+)\s+)?(?:distribution|collection|donation)\s+centers?\b(?=\s+from\b|\s*[.:]?\s*$))", re.I)
_PASSIVE = re.compile(
    part._START + r"(?:(?P<org>" + _ORG + r")\s*:\s*)?(?P<object>donations)\s+are\s+"
    r"(?:now\s+|still\s+)?being accepted\s+(?P<method>online|for\s+(?:wild)?fire\s+relief"
    r"(?:\s+efforts)?(?:\s+in\s+(?:(?:Southern|Northern)\s+)?California)?)" + _STOP, re.I)


def _label(verb, obj, cue, serve=False):
    start, end = verb or obj
    return dict(operation="volunteer" if serve else "donate", core=part.SERVE if serve else part.GIVE,
                start=start, end=end, verb=verb, obj=obj, direction="do", cue=cue)


_SHARED = re.compile(
    part._START + r"(?P<verb>give)\s+(?P<one>time|money)\s+(?P<link>or|and)\s+(?P<two>time|money)\s+"
    r"to help (?:people|families|residents) (?:impacted|affected|displaced) by (?:the )?(?:wild)?fires?"
    + _STOP, re.I)
_FORM = re.compile(
    part._START + r"to (?:assist|help|support) (?:people|families|residents|those) "
    r"(?:impacted|affected|displaced) by (?:the )?(?:(?:Eaton|Palisades|Los Angeles|LA) )?(?:wild)?fires?,\s*"
    r"(?:(?P<route>check out|visit)\s+(?P<site>(?:the )?(?:city|county) of [a-z -]+ website)\s+and\s+)?"
    r"(?P<verb>complete|fill out|submit)\s+(?:(?:their|the|our|this)\s+)?"
    r"(?P<object>(?:disaster relief )?donation interest form)" + _STOP, re.I)


def offers(s):
    if (m := _SHARED.fullmatch(s)) and m["one"].lower() != m["two"].lower():
        for field in ("one", "two"):
            serve = m[field].lower() == "time"
            p = _label(m.span("verb"), m.span(field), m.span(), serve)
            # 共用动词，保留两个不同的对象位置。不给付出时间者另编志愿任务。
            p.update(start=m.start("verb") if field == "one" else m.start(field),
                     end=m.end(field))
            if m["link"].lower() == "or":
                p["connector"] = m.span("link")
            if serve:
                p.update(operation="contribute_time", review_fields=["volunteer_task"])
            yield p
    if m := _FORM.fullmatch(s):
        p = _label(m.span("verb"), m.span("object"), m.span())
        p.update(operation="donation_interest", end=m.end("object"), registration_role=True)
        if m["site"]:
            p.update(route_verb=m.span("route"), route_target=m.span("site"))
        yield p
    m = _CAN.fullmatch(s) or _DETAIL.fullmatch(s)
    if m:
        for a in _ACT.finditer(s, *m.span("actions")):
            obj = a.span("object") if a["object"] else None
            p = _label(a.span("verb"), obj, m.span(), a["verb"].lower() == "volunteer")
            if m["ifpart"]:
                p["scope_if"] = m.span("ifpart")
            if a["verb"].lower() == "give":
                # 旧表把献血视为整个动作。沿用主位置，另存动宾边界。
                p["end"] = a.end()
            if m.groupdict().get("sites"):
                # 这些页面用于了解详情。不能把综合网页当成捐款表，也不能猜两个链接各管哪项。
                p["information"] = [site.span() for site in _URL.finditer(s, *m.span("sites"))]
                p["review_fields"] = ["channel_purpose"]
            elif m.groupdict().get("form"):
                p.update(route_verb=m.span("use"), route_target=m.span("form"), review_fields=["form_reference"])
            yield p
    if m := _ONLY.fullmatch(s):
        p = _label(m.span("verb"), m.span("object"), m.span())
        p["restrictions"] = [m.span("only"), m.span("limit")]
        yield p
    if m := _OPEN.match(s) or _PASSIVE.fullmatch(s):
        p = _label(None, m.span("object"), m.span())
        p.update(context=m.span("org") if m["org"] else None, acceptance=m.span("method"))
        if m["method"].lower().startswith("at "):
            p["review_fields"] = ["place", "time"]
        if not m["org"]:
            p.update(pending=True, review_fields=["recipient"])
        yield p


# 缺少服务所指或跨句才能看出活动性质时，记录复读位置。不能凭团队口号或网址直接判断。
_THIS = re.compile(
    part._START + r"to\s+(?P<verb>sign up|register|apply)\s+for\s+"
    r"(?P<object>this (?:camp|program|service)),\s*(?:please\s+)?(?P<go>visit|contact)\s+"
    r"(?P<place>(?:the\s+)?[\w'’ -]+\s+(?:department|office|center)|" + _SITE + r")\s*[:.]?\s*$", re.I)
_JOIN = re.compile(part._START + r"(?P<verb>join)\s+us\s+(?P<when>(?:on\s+)?(?:Monday|Tuesday|Wednesday|"
                   r"Thursday|Friday|Saturday|Sunday),\s+[A-Za-z]+\s+\d{1,2},\s+\d{4})\s+"
                   r"at\s+(?P<place>[\w'’ -]+)" + _STOP, re.I)
_ACTIVITY = re.compile(r"\bvolunteer (?:festival|event|day|activity|drive)\b", re.I)


def reference(s):
    if m := _THIS.fullmatch(s):
        yield dict(operation="registration", core=None, verb=m.span("verb"), obj=m.span("object"),
                   start=m.start("verb"), end=m.end("object"), direction="do", cue=m.span(),
                   route_verb=m.span("go"), route_target=m.span("place"), pending=True,
                   review_fields=["service_reference", "beneficiary"])


_LIST_ROUTE = re.compile(part._START + r"(?P<verb>check out|visit|see)\s+(?P<object>this list)\s+"
                         r"from\s+(?:the\s+)?[\w'’ -]+\s+department" + _STOP, re.I)
_INTEREST = re.compile(r"^interested in (?:volunteering|donating (?:goods|money)) "
                       r"(?:or|and) (?:volunteering|donating (?:goods|money))\?$", re.I)


def check_join(text, sentence, offset, rows):
    """只核对紧接活动说明的时间地点邀请。跨句支持位置不能直接给出肯定。"""
    m = _JOIN.fullmatch(sentence)
    lookup = _LIST_ROUTE.fullmatch(sentence)
    if not m and not lookup:
        return
    prior = text[:offset].rstrip()
    # 只读取前一句，上一句必须自己包含活动说明。
    span = next(reversed(list(base.sentences(prior))), None)
    if not span:
        return
    if lookup:
        # 前一句只问公众是否有兴趣。查哪张表仍需人确认，不标成已经捐赠。
        if _INTEREST.fullmatch(prior[slice(*span)]):
            for row in rows:
                if (row["rule"] == "R.locate" and row["core"] == "OTHER" and not row["support"]
                        and row["start"] == offset + lookup.start("verb")):
                    row.update(kind="U", rule="U.public_list", possible=["P"], operation="lookup",
                               verb=[offset+x for x in lookup.span("verb")],
                               obj=[offset+x for x in lookup.span("object")],
                               support=[list(span)], review_fields=["list_reference"], step=None)
        return
    activity = _ACTIVITY.search(prior, *span)
    if not activity:
        return
    start, end = m.span("verb")
    span_verb = [offset + start, offset + end]
    for row in rows:
        if row["rule"] == "R.unlinked" and row["start"] == span_verb[0]:
            row.update(kind="U", rule="U.activity_reference", possible=["P"], core=part.SERVE,
                       operation="join", verb=span_verb, support=[list(activity.span())],
                       review_fields=["activity_reference", "event"], step=None,
                       condition_cues=[[offset + a, offset + b] for a, b in (m.span("when"), m.span("place"))])
