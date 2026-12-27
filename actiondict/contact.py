"""E.3.8。核实求助者、接听方、事项及每种方式。一个号码本身不能决定求助任务。"""
from collections import defaultdict
import re

from . import access, choices, guidance as g, relations, revision
from .access import annotate, links, mixed_public, options, tie_roles
from .modern import _r10 as base


# 不查号码库。只标文字给的号码，不补区号或代填办理方式。
_TEL = (r"(?:\+?1[ .-]?)?(?:\([0-9]{3}\)|[0-9]{3})[ .-]?[0-9]{3}[ .-]?"
        r"(?:[0-9]{4}|[A-Z]{4} \([0-9]{4}\))")
_END = r"[.!]?$"
_HEAD = (r"(?P<audience>(?:county )?residents|survivors|you) (?:can|may) (?:also )?"
         r"(?:get|receive) (?P<time>24/7) (?:mental health |emotional )?support by ")
_LINE = (r"(?P<v>calling|texting)(?: or (?P<v2>texting|calling))? (?:the )?"
         r"(?P<name>(?:Los Angeles|LA) County Help Line for Mental Health (?:&|and) Substance Use Services"
         r"|CalHOPE Warm Line|(?:SAMHSA['’]s )?Disaster Distress Helpline) at (?P<num>" + _TEL + r")")
_PRIMARY = re.compile(_HEAD + _LINE + _END, re.I)
_NEXT = re.compile(r"(?:(?:or|and) )?" + _LINE + _END, re.I)


def _list(s, offset, batch):
    """对照同句中全部旧判再允许共享。有撤回、重复对象、竞争解释或遗漏项都不借用。"""
    matches, names, numbers = [], set(), set()
    position = offset
    for part in s.split(";"):
        segment = part.strip()
        start = position+len(part)-len(part.lstrip())
        position += len(part)+1
        m = (_NEXT if matches else _PRIMARY).fullmatch(segment)
        if (not m or (m["v2"] and m["v"].lower() == m["v2"].lower())
                or not _number(m["num"])):
            return []
        name = m["name"].lower().replace("&", "and").replace("los angeles ", "la ")
        name = re.sub(r"^samhsa['’]s ", "", name)
        # 北美号码去掉国家码后为十位。只在同一列举内检查是否重复。
        number = re.sub("[^0-9]", "", m["num"])[-10:]
        if name in names or number in numbers:
            return []
        names.add(name)
        numbers.add(number)
        rows = batch.get((start, start+len(segment)), [])
        if len(rows) != 1 or not _shared(rows[0], m, start, not matches):
            return []
        matches.append((m, start, rows[0]))
    return matches


_DIAL = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "22233344455566677778889999")


def _number(value):
    # 机构有时在四个字母后另给对应数字。两种写法有冲突时不替其选择。
    alias = re.search(r"([A-Za-z]{4}) \(([0-9]{4})\)$", value)
    if not re.fullmatch(_TEL, value, re.I | re.ASCII):
        return False
    if not alias:
        return True
    return alias[1].upper().translate(_DIAL) == alias[2]


_LEAD = r"^(?:[-•] *)?(?:(?:county )?(?:residents|survivors|you) (?:can|may|should) (?:also )?|please )?"
_HELP = re.compile(
    r"^(?:(?P<condition>anyone (?:feeling )?(?:overwhelmed or )?in distress because of (?:the )?(?:wild)?fires?) "
    r"(?:can|may) |(?P<if>if you(?:['’]re| are) looking for someone to talk to for emotional support), (?:please )?|"
    + _LEAD + r")(?P<v>call|text)(?: or (?P<v2>text|call))? (?:the )?"
    r"(?P<name>(?:LACDMH[- ]run )?Fire Support Line|(?:SAMHSA['’]s )?Disaster Distress Helpline|"
    r"Department of Mental Health['’]s (?P<all>24/7) Helpline)(?: (?P<hours>24/7))? at:? "
    r"(?P<num>" + _TEL + r")(?: (?P<purpose>to (?:receive (?:free )?crisis counsel[l]?ing|"
    r"speak to a mental health professional about mental health-related challenges or concerns)))?" + _END, re.I)
_AGENCY = re.compile(
    _LEAD + r"(?P<v>call|contact) (?:the )?(?P<name>California Department of Insurance Hotline|"
    r"IRS (?:Toll-Free )?Disaster (?:Assistance )?Hotline|FEMA Helpline)"
    r"(?: for help)? at (?P<num>" + _TEL + r")(?: for assistance in multiple languages)?" + _END, re.I)
_PENDING = re.compile(
    r"^(?P<condition>once [1-9][0-9]* days or more have passed since you filed your insurance claim,? "
    r"and you have not received your settlement),? (?:please )?(?P<v>contact|call) (?:the )?"
    r"(?P<name>FEMA Helpline) at (?P<num>" + _TEL + r")" + _END, re.I)
_PROPERTY = re.compile(
    r"^(?P<purpose>for questions or to submit an M&C claim), (?P<request>(?:please )?(?P<v>call)) "
    r"(?P<num>" + _TEL + r")" + _END, re.I)
_HOUSING = re.compile(
    r"^(?P<purpose>emergency housing via Airbnb(?:\.org)? and 211 LA): (?P<v>call|dial) "
    r"(?P<num>211|2-1-1) or (?P<visit>visit) (?P<site>211LA\.org/LA-Wildfires)" + _END, re.I)
_LEGAL = re.compile(
    r"^the hotline is available to connect (?P<who>survivors) to (?P<what>free legal (?:services|help|aid)) "
    r"(?P<limit>in qualifying counties who cannot afford an attorney)\.$", re.I)
_SURVIVORS = re.compile(r"^survivors (?:may|can) (?P<v>call|dial) (?P<num>" + _TEL + r")" + _END, re.I)
_DEBRIS = re.compile(
    r"^(?:please )?(?P<v>contact|call) (?:the )?(?P<name>(?:fire )?debris removal hotline) at "
    r"(?P<num>" + _TEL + r")(?P<partial> \((?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)\.)?" + _END, re.I)
_SPECIALIST = re.compile(
    r"(?:(?<=\.gov\. )|^)(?P<purpose>to speak (?:to|with) a FEMA specialist)(?: directly)?,? (?:please )?"
    r"(?P<v>call) (?:the )?(?P<o>FEMA helpline) at (?P<num>" + _TEL + r")" + _END, re.I)
_CALL_SITE = re.compile(
    r"^residents (?:can|may) (?P<v>call) or (?P<site>visit) (?P<num>211) online "
    r"(?P<purpose>for information (?:on|regarding|about) emergency housing,? and social and health services)"
    + _END, re.I)
_PROVIDER = re.compile(r"\b(?P<org>211 LA) (?:disseminates|provides|shares) [^.!?;]+?"
                       r"\b(?:via|by) (?P<mode>phone)(?:,| and )", re.I)


def candidates(s):
    # .gov 可能把后面的新句留在同一个程序单元。只为新句自带的目的和电话补候选。
    available = list(access.candidates(s))
    yield from available
    m = _SPECIALIST.search(s)
    if (m and _number(m["num"]) and
            not any(links._overlap(p.get("verb"), m.span("v")) for _, p in available)):
        yield "A", dict(choices._act(m, "fema_contact"), purpose=m.span("purpose"),
                        channel="phone", route_target=m.span("num"), recipient_span=m.span("o"))


def _role(row, s, start):
    # 机构通过电话发布消息。介词后的名词不是让居民拨打电话的指令。
    if row["kind"] != "A" or row["rule"] != "A.link" or row["core"] != "K-R12-02":
        return False
    for m in _PROVIDER.finditer(s):
        if (row.get("verb") == g._span(start, m.span("mode"))
                and choices._inside(row.get("obj"), g._span(start, m.span("org")))
                and not re.search(r"\b(?:please|can|call|dial|visit|contact|should)\b", m[0], re.I)):
            row.update(kind="B", rule="B.provider_channel", scope_source=g._span(start, m.span("org")),
                       method_span=row["verb"], access="", step=None, core=None, frame="", patterns=[], verb=None, obj=None)
            return True
    return False


def _event(text, s):
    return ((base.has(base.LOCAL, text) and base.has(base.FIRE, text) or options.CITY_IMPACT.search(text))
            and not base.has(base.OTHER + "|" + base.FUTURE, s)
            and not relations.dispute(s) and not g.modern.review_context()[0].CUES["offtopic"].search(s))


def _anchor(row, span):
    return (choices._inside([row["start"], row["end"]], span)
            and all(not row.get(k) or choices._inside(row[k], span) for k in ("verb", "obj")))


def _write(row, m, start, action, core, first=None):
    def span(k):
        return g._span(start, m.span(k)) if m.groupdict().get(k) else None
    target = span("num")
    methods = []
    for k in ("v", "v2"):
        if p := span(k):
            mode = "text" if m[k].lower().startswith("text") else "phone"
            methods.append([mode, *p])
    name = span("name")
    row.update(kind="A", rule="A."+action, operation=action, core=core, step=None,
               start=methods[0][1], end=(name or target)[1], clause=[start, start+len(m.string)],
               verb=methods[0][1:], obj=name or target, route_target=target, contact_methods=methods,
               cue=g._span(start, m.span()), access="|".join(sorted(v[0] for v in methods)),
               entries=[], risks=[], frame="", patterns=[])
    for k in ("possible", "date_pending", "review_fields", "deadline_only"):
        row.pop(k, None)
    if name:
        row["recipient_span"] = name
    if site := span("site"):
        if m.groupdict().get("visit"):
            row["information"] = [site]
        row["contact_methods"].append(["website", *(span("visit") or site)])
        row["access"] += "|website"
    if span("partial"):
        row["review_fields"] = ["hours"]
    if p := span("purpose"):
        row["purpose_span"] = p
    if p := span("condition") or span("if"):
        row["condition_cues"] = [p]
    if first:
        root, base_offset = first
        row["availability_span"] = g._span(base_offset, root.span("time"))
        row["context"] = g._span(base_offset, root.span("audience"))
        if base_offset != start:
            row["support"] = [[base_offset, base_offset+root.start("v")]]
    elif p := span("hours") or span("all"):
        row["availability_span"] = p


def _legal(text, s, offset, row):
    # 只接同段、紧前、完整的资格说明。连续多个号码、媒体联系和跨项目都不能补目的。
    m = _SURVIVORS.fullmatch(s)
    if (not m or row["rule"] != "U.contact_purpose" or row.get("route_target") != g._span(offset, m.span("num"))
            or not _number(m["num"]) or row["verb"] != g._span(offset, m.span("v"))):
        return
    end = offset+len(s)
    if (offset and text[offset-1] not in " \t") or re.search(
            base.PHONE + r"|\b(?:hot[- ]?line|help[- ]?line|instead|correction|closed)\b",
            text[end:].split("\n", 1)[0], re.I):
        return
    lead = text[:offset].rstrip(" \t")
    if (not lead.endswith(".") or not _anchor(row, [offset, offset+len(s)])
            or ";" in lead.rsplit("\n", 1)[-1] or re.search(base.PHONE, lead.rsplit("\n", 1)[-1])):
        return
    left = max(lead.rfind(c, 0, len(lead)-1) for c in ".!?\n;") + 1
    prev = lead[left:].lstrip(" \t")
    scope = _LEGAL.fullmatch(prev)
    if not scope:
        return
    origin = len(lead)-len(prev)
    _write(row, m, offset, "call_legal_help", "K-R09-04")
    row.update(fee="free", support=[[origin, len(lead)]], purpose_span=g._span(origin, scope.span("what")),
               condition_cues=[g._span(origin, scope.span("limit"))])
    # 旧条件中的支付能力限制只约束受益人。本次不把它读成禁止拨号。
    if not _event(text, s):
        g._hold(row, "event", {"A"})
        row["review_fields"] = ["event"]


def _help_link(row, m, start):
    """保留原来落在同一求助目的或条件中的动词，不能把无关位置挪到热线。"""
    verb, obj = row.get("verb"), row.get("obj")
    if not verb or not obj:
        return False
    for k in ("purpose", "if"):
        if m[k]:
            within = g._span(start, m.span(k))
            if choices._inside(verb, within) and choices._inside(obj, within):
                return True
    return (verb == g._span(start, m.span("v"))
            and any(m[k] and choices._inside(obj, g._span(start, m.span(k))) for k in ("name", "purpose", "num")))


def _ordinary(s, start, row):
    for pattern, action, core in (
        (_HELP, "contact_support", "K-R10-01"), (_AGENCY, "contact_program", None),
        (_PENDING, "contact_program", None), (_PROPERTY, "property_claim_inquiry", None),
        (_DEBRIS, "fire_debris_contact", "K-R04-03"),
        (_CALL_SITE, "housing_referral", "K-R12-02"),
    ):
        m = pattern.fullmatch(s)
        if not m:
            continue
        if pattern != _CALL_SITE and not _number(m["num"]):
            return
        if m.groupdict().get("v2") and m["v2"].lower() == m["v"].lower():
            return
        if pattern == _PROPERTY:
            if (row["rule"] != "R.unlinked" or row["prior_rule"] != "U5" or row["core"] != "OTHER"
                    or row["start"] != start+m.start("request")
                    or row["end"] != start+m.end("num")):
                return
        elif pattern == _DEBRIS:
            if (row["kind"] != "U" or row["rule"] != "R.source_scope" or row["frame"] != "F045"
                    or row["core"] != core or row.get("verb") != g._span(start, m.span("v"))
                    or not choices._inside(row.get("obj"), g._span(start, m.span("name")))):
                return
        elif pattern == _CALL_SITE:
            if (row["rule"] != "A.link" or row["core"] != core or row.get("verb") != g._span(start, m.span("site"))
                    or row.get("obj") != g._span(start, m.span("num"))):
                return
        else:
            if row["rule"] not in ("A.link", "U.speech_or_channel"):
                return
            if pattern == _HELP:
                if (row["core"] != core or not _anchor(row, [start, start+len(s)])
                        or not _help_link(row, m, start)):
                    return
            elif (row.get("verb") != g._span(start, m.span("v")) or not any(
                    choices._inside(row.get("obj"), g._span(start, m.span(k))) for k in ("name", "num"))):
                return
        _write(row, m, start, action, core)
        return


def _safe(row):
    return (row["kind"] in {"A", "U", "X"} and row["direction"] == "do" and not row.get("operation")
            and row.get("prior_rule") not in g._RETRACTED | g._CONFLICT
            and not any(row.get(k) for k in ("alternatives", "reader_confirmed", "support", "candidate_span",
                                            "date_pending")))


def _single(row):
    return (_safe(row) and not row["risks"] and not row.get("review_fields") and not row["entries"]
            and (row["kind"] != "U" or row.get("possible", ["A"]) == ["A"]))


def _housing(rows, s, offset):
    m = _HOUSING.fullmatch(s)
    if not m or len(rows) != 2 or not all(_single(row) for row in rows):
        return
    a, b = sorted(rows, key=lambda r: r["start"])
    if (a["rule"] != "U.speech_or_channel" or b["rule"] != "R.locate"
            or any(r["kind"] != "U" or r["core"] != "K-R12-02" for r in (a, b))
            or a.get("verb") != g._span(offset, m.span("v")) or a.get("obj") != g._span(offset, m.span("num"))
            or b.get("verb") != g._span(offset, m.span("visit"))
            or not choices._inside(b.get("obj"), g._span(offset, m.span("site")))):
        return
    _write(a, m, offset, "housing_referral", "K-R12-02")
    revision._exclude(b, "linked_channel")
    b.update(core=None, verb=None, obj=None, frame="", patterns=[], scope_source=a["cue"], access="")


_ATTACHED = re.compile(r"[ \t]+(?:at[ \t]+)?(?P<num>" + _TEL + r")(?=$|[.,;! \t])", re.I)


def _direct_route(row, text):
    if (row.get("operation") != "fema_contact" or row["kind"] != "A" or row["direction"] != "do"
            or not row.get("verb") or not row.get("obj") or row.get("review_fields") or row["risks"]
            or text[slice(*row["verb"])].lower() != "call"):
        return
    end = row["clause"][1]
    m = _ATTACHED.match(text, row["obj"][1], end)
    if (m and _number(m["num"]) and (not row.get("route_target") or row["route_target"] == list(m.span("num")))
            and row["access"] in ("", "phone")
            and not re.search(base.PHONE, text[m.end():end])):
        row.update(route_target=list(m.span("num")), contact_methods=[["phone", *row["verb"]]], access="phone")


def _annotate_number(row, text):
    """不把同一分句里的网站当成拨号对象。旧入口字段保留，另记与动词直接相连的渠道。"""
    if (row["rule"] != "A.link" or row["core"] != "K-R12-02" or not row.get("verb") or not row.get("obj")):
        return
    verb, obj = row["verb"], row["obj"]
    if (text[slice(*verb)].lower() in ("call", "calling", "dial") and text[verb[1]:obj[0]].isspace()
            and text[slice(*obj)] in ("211", "2-1-1")):
        row["contact_methods"] = [["phone", *verb]]
        row["route_target"] = list(obj)
        row["access"] = "|".join(sorted(set(filter(None, row["access"].split("|"))) | {"phone"}))


def _shared(row, m, offset, first):
    if (not _safe(row) or row["core"] != "K-R10-01"
            or not _anchor(row, [offset+m.start("v"), offset+m.end("num")])):
        return False
    if first:
        return (row["kind"] == "U" and row["rule"] == "S.entry" and row["prior_rule"] == "3d"
                and row["risks"] == ["time_link"] and row.get("review_fields") == ["date"]
                and row.get("possible", ["S"]) == ["S"]
                and row["entries"] == [["phone", *g._span(offset, m.span("num"))]])
    return (row["kind"] == "X" and row["rule"] == "keep.X" and row["prior_rule"] == "1f"
            and not row["risks"] and not row.get("review_fields") and not row["entries"])


def review_group(text, rows):
    if "24/7" not in text:
        return
    batch = defaultdict(list)
    for row in rows:
        batch[tuple(row["clause"])].append(row)
    for a, b in base.sentences(text):
        s = text[a:b]
        if "24/7" not in s or "\n" in s or "\r" in s or not _event(text, s):
            continue
        arms = _list(s, a, batch)
        if arms and sum(a <= r["start"] < b for r in rows) == len(arms):
            first = arms[0][:2]
            for m, start, row in arms:
                _write(row, m, start, "contact_support", "K-R10-01", first)


def review(text, sentence, offset, rows):
    access.review(text, sentence, offset, rows)
    if not rows or not re.search(r"\b(?:call(?:ing)?|phone|dial|contact|text(?:ing)?)\b", sentence, re.I):
        return
    for row in rows:
        _direct_route(row, text)
        if _single(row) and not _role(row, sentence, offset):
            _annotate_number(row, text)
    if len(rows) == 1 and rows[0]["rule"] == "U.contact_purpose" and _single(rows[0]):
        _legal(text, sentence, offset, rows[0])
        return
    if not _event(text, sentence):
        return
    if _HOUSING.fullmatch(sentence):
        _housing(rows, sentence, offset)
        return
    if any(r["rule"] in g._RETRACTED or r.get("prior_rule") in g._RETRACTED for r in rows):
        return
    current = [r for r in rows if r["kind"] != "X"]
    if _PROPERTY.fullmatch(sentence) and not current:
        current = [r for r in rows if r["rule"] == "R.unlinked"]
    if len(current) == 1 and _single(current[0]):
        _ordinary(sentence, offset, current[0])
