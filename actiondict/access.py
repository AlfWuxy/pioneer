"""E.3.7。检查已提名服务的实际入口、受益人和所属项目。"""
import re

from . import boundaries, choices, guidance as g, headings, revision, schedules
from .headings import annotate, candidates, links, mixed_public, options, tie_roles


def _within(row, start, end):
    return start <= row["start"] < row["end"] <= end


def _set_entries(row, values):
    row["entries"] = [list(p) for p in sorted(set(map(tuple, values)), key=lambda v: (v[1], v[2], v[0]))]
    row["access"] = "|".join(sorted({p[0] for p in row["entries"]}))


def _review(row, why, role="S"):
    g._hold(row, why, {role})
    row["review_fields"] = sorted(set(row.get("review_fields", [])) | {why})


def _exclude(row, why, pos):
    # 无法成立的入口留在原始 e2 记录。主层不再把它展示为有效地址或日期。
    revision._exclude(row, why)
    _set_entries(row, [])
    row.update(core=None, verb=None, obj=None, patterns=[], frame="", scope_source=pos)


def _wrong_place(text, entry, clause):
    k, a, b = entry
    if k != "place" or not clause[0] <= a < b <= clause[1]:
        return False
    part = text[a:b]
    after = text[b:clause[1]]
    if re.search(r"\bpost$", part, re.I) and re.match(
            r"^[-–](?:(?:Eaton|Palisades|Los Angeles|LA) )?(?:wild)?fires?\b", after, re.I):
        return True
    if re.search(r"\b(?:Unified |Public )?School$", part, re.I) and re.match(r"^\s+District\b", after, re.I):
        # 学区归属不能充当到场地址。学校作为实际服务点的用法不受影响。
        return bool(re.match(r"^in ", part, re.I) and re.search(
            r"\b(?:children|students|families|staff|employees)\s+$", text[clause[0]:a], re.I))
    return bool(re.fullmatch(r"to (?:provide|offer) (?:support and )?(?:shelter|care|support)", part, re.I))


_AGREEMENT = re.compile(r"\b(?:lease|agreement|contract)\s*[—–,-]?\s*effective on or (?P<by>before )", re.I)
_GROUPS = re.compile(
    r"^(?:[A-Z][\w’'-]* )+(?:is|are) offering (?:free )?"
    r"(?P<service>meeting (?:space )?and (?:office )?workspace|office space|workspace) (?P<where>at [^.;!?]+) "
    r"for (?:(?:nonprofit|non-profit) organizations|nonprofits)(?: and community partners)? "
    r"displaced by (?:the )?(?:(?:LA|Los Angeles) (?:County )?)?(?:wild)?fires?[.!]?$", re.I)
_GENERAL = re.compile(
    r"^(?P<what>(?:County|City) services) (?:will continue to be|will be|are) available to "
    r"(?:residents|those|people) (?:affected|impacted|displaced) by (?:the )?[^:;.!?]+? "
    r"at (?:\d+|one|two|three|several) (?:new )?locations? (?:starting|beginning) [^:;.!?]+[:.]?$", re.I)
_PERMIT = re.compile(
    r"\bwho (?:didn['’]t|did not) opt[- ]in to (?:the )?(?:government )?(?P<old>debris removal) program "
    r"(?P<need>need (?:a |an )?(?:fire )?debris removal permit) (?P<by>by)\b", re.I)
_DRC = re.compile(r"\b(?P<service>FEMA Disaster Recovery Cent(?:er|re)s?)(?: \(DRCs?\))?"
                  r" serving (?P<who>survivors of (?:the )?[^;.!?]*?(?:wild)?fires?) "
                  r"(?:will remain|remain|will be|are) open\b", re.I)
_OTHER = (
    ("shower", re.compile(r"\b(?:free )?showers?\b", re.I)),
    ("navigation", re.compile(r"\bdisaster relief navigator\b", re.I)),
)


def _topic(row, raw, offset):
    # 服务形式不能自动推出以前的申请、领取或捐赠主题。重新定位的动作不继承旧步骤。
    if row.get("operation"):
        return
    if row["core"] == "K-R06-01" and (m := _DRC.search(raw)):
        obj = g._span(offset, m.span("service"))
        if _within(row, *obj):
            row.update(start=obj[0], end=obj[1], core="K-R12-01", obj=obj, verb=None, step=None,
                       context=g._span(offset, m.span("who")), patterns=[], frame="",
                       rule="S.recovery_center", operation="recovery_center")
    if row["core"] == "K-R06-08":
        for operation, pattern in _OTHER:
            if (m := pattern.search(raw)) and _within(row, offset+m.start(), offset+m.end()):
                obj = g._span(offset, m.span())
                row.update(start=obj[0], end=obj[1], obj=obj, verb=None, step=None, patterns=[], frame="",
                           core=None, rule="S." + operation, operation=operation)
                return


def _isolated(row):
    return not any(row.get(k) for k in ("operation", "support", "risks", "review_fields", "date_pending"))


def _matches(row, span):
    return _within(row, *span) and (not row.get("obj") or choices._inside(row["obj"], span))


def _entry(text, row):
    a, b = row["clause"]
    raw = text[a:b]
    old = row["entries"]
    if _isolated(row) and len(old) == 1:
        kind, x, y = old[0]
        if kind == "place" and (m := _GROUPS.fullmatch(raw)):
            whole = row["start"] == a and row["end"] == a + len(raw.rstrip(".!")) and not row.get("obj")
            if ([x, y] == g._span(a, m.span("where")) and
                    (whole or _matches(row, g._span(a, m.span("service"))))):
                _exclude(row, "organization_only", g._span(a, m.span()))
                return
        if (kind == "deadline" and row["core"] == "K-R04-01" and (m := _PERMIT.search(raw))
                and x == a+m.start("by") and _matches(row, g._span(a, m.span("old")))):
            # 期限针对持有许可，不能证明有政府清障的登记入口。
            _review(row, "permit_requirement", "A")
            row.update(core=None, frame="", patterns=[], scope_source=g._span(a, m.span("need")),
                       condition_cues=[[x, y]], obj=None, verb=None)
            _set_entries(row, [])
            return
    if row["core"] == "OTHER" and (m := _GENERAL.fullmatch(raw)):
        if _within(row, a+m.start("what"), a+m.end("what")):
            _review(row, "service_identity")
            return
    # 在入口所属的原分句或支持片段内定位。去掉某一处误连不能清空其他入口。
    delays, eligibility = {}, {}
    regions = [row["clause"], *row["support"]]
    for u, v in regions:
        segment = text[u:v]
        for mode, x, y in schedules.response_times(segment, u):
            delays[x, y] = mode
        if re.search(r"\b(?:tenant|renter)\b.+\bis defined as\b", segment, re.I):
            for m in _AGREEMENT.finditer(segment):
                eligibility[u+m.start("by")] = u+m.start()
    keep, ignored, processing, qualifiers = [], [], [], []
    for entry in old:
        kind, x, y = entry
        region = next((p for p in regions if p[0] <= x < y <= p[1]), None)
        if region and _wrong_place(text, entry, region):
            ignored.append([x, y])
        elif kind in ("time", "deadline") and (x, y) in delays:
            processing.append([delays[x, y], x, y])
        elif kind == "deadline" and x in eligibility:
            qualifiers.append([eligibility[x], y])
        else:
            keep.append(entry)
    if qualifiers:
        row["eligibility_dates"] = qualifiers
        if (_isolated(row) and row["core"] == "OTHER" and len(old) == 1
                and row["start"] == a and row["end"] == b and not row.get("obj")):
            _exclude(row, "eligibility_date", qualifiers[0])
            return
    if processing:
        row["turnaround"] = processing
        if (row["core"] == "K-R10-01" and _isolated(row) and len(old) == 1 and processing[0][0] == "assessment"
                and (bound := schedules.local_phone(raw, text, b, row.get("obj")))):
            phone, support, additional = bound
            keep.append(phone)
            row["support"] = [support]
            row["turnaround"].extend(additional)
    if processing or ignored or qualifiers:
        if ignored:
            row["rejected_places"] = ignored
        _set_entries(row, keep)
        row["step"] = None
        place = any(k == "place" and a <= x < y <= b for k, x, y in keep)
        status, _ = boundaries.service_policy("S", row["risks"], place_independent=place)
        if not keep or status == "U" or (row.get("date_pending") and not place):
            _review(row, "access_link")
            return
        row["rule"] = "S.access_checked"
    _topic(row, raw, a)


_PET = re.compile(r"^\s*pet food pantry\s*:", re.I)


def _pet(sentence, offset, rows):
    if not (title := _PET.match(sentence)):
        return
    services = [r for r in rows if r["kind"] == "S"]
    if len(services) != 2:
        return
    head, task = sorted(services, key=lambda r: r["start"])
    span = g._span(offset, title.span())
    if (head["core"] != "K-R14-02" or head["rule"] != "S.entry" or head.get("operation")
            or task.get("operation") != "pet_pickup" or task["rule"] != "S.pet_pickup"
            or not _within(head, *span) or task["start"] < span[1] or head["clause"] != task["clause"]
            or head["direction"] != task["direction"] or not head["entries"]
            or any(r.get(k) for r in services for k in ("risks", "review_fields", "support", "date_pending"))):
        return
    # 新时段包含旧时刻的每一部分，且没有单独的站点、电话或其他时间。
    times = [p[1:] for p in task["entries"] if p[0] == "time"]
    if len(times) == 1 and all(k == "time" and choices._inside([a, b], times[0]) for k, a, b in head["entries"]):
        _exclude(head, "service_heading", span)


def review(text, sentence, offset, rows):
    headings.review(text, sentence, offset, rows)
    for row in rows:
        if row["kind"] == "S":
            _entry(text, row)
        elif row["kind"] == "U":
            schedules.resolve(text, row, [offset, offset + len(sentence)])
    _pet(sentence, offset, rows)
