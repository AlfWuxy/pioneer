"""核对旧 A.context 的实际谓词。缺失的关系只提示，旧主题保留在历史记录。"""
from bisect import bisect_left, bisect_right
from collections import defaultdict
from dataclasses import dataclass
from typing import Optional
import re

from . import evidence, guidance as g, relations
from .modern import _r11 as base
from .evidence import annotate, candidates, links, mixed_public, options, tie_roles


@dataclass(frozen=True)
class Reading:
    operation: str
    core: Optional[str]
    verb: tuple
    obj: Optional[tuple]
    cue: tuple
    direction: str
    alternative: Optional[tuple] = None
    support: tuple = ()

    @property
    def end(self):
        return (self.obj or self.verb)[1]


# 以下只用于重新核对已有提名。每个动作必须直接带有与之匹配的对象。
# 细分主题无法确定时不沿用仅由旧名词推定的主题。
_DET = r"(?:(?:the|a|an|your|their|any|this|our)\s+)?"
_SITE = r"(?:https?://)?[\w.-]+\.(?:org|gov|edu|com|net)\b(?:/[\w/-]*)?"
_MAIL = r"[\w.+-]+@[\w.-]+\.\w+"
_GROUP = r"(?:SBA|FEMA|USPS|IRS|Red Cross|Postal Service|Department of Insurance)"
_NUMBER = r"(?:1[-. ]?)?(?:\(\d{3}\)|\d{3})[-. ]?\d{3}[-. ]?\d{4}"
_CLEANUP = (
    r"(?:(?:government|county|state)[- ](?:run|managed|sponsored) |Army Corps of Engineers |"
    r"USACE |public |private |federal |phase 2 |fire |wildfire )*debris (?:removal|cleanup|clearance)"
    r"(?: program| project| process)?"
)
_FORMS = [
    # 选择、申请与咨询的对象不能互换。退出项目不等于自行清障，地点也不证明到场办理。
    ("join_cleanup", "", r"opt(?:[- ]in to| into|[- ]in for)|sign up for|enroll in", _CLEANUP),
    ("decline_cleanup", "", r"opt[- ]out of|withdraw from", _CLEANUP),
    ("choose_cleanup", "", r"opt[- ]in or opt[- ]out of", _CLEANUP),
    ("prepare_evacuation", "", r"prepare to|be ready to|be prepared to", r"evacuate|leave (?:immediately|now)"),
    ("close_windows", "", r"close|shut", r"(?:all |exterior |outside )?(?:windows|doors)(?: and (?:windows|doors))?"),
    ("close_windows", "", r"keep", r"(?:all |exterior |outside )?(?:windows|doors)(?: and (?:windows|doors))? (?:tightly )?(?:closed|shut)"),
    ("check_in", "", r"check in at|report to", r"(?:repopulation cent(?:er|re)|check[- ]?point|staging area)"),
    ("reentry", "", r"enter|reenter|return to", r"(?:reopened|re-opened|newly reopened) (?:zones?|areas?|neighborhoods?)"),
    ("download_alert_app", "", r"download|install", r"(?:Genasys |emergency |wildfire |county )*alerts? (?:mobile )?app"),
    ("alert_site", "", r"visit|go to", _SITE + r"\s+to (?:view|check|look up) (?:your |their )?evacuation (?:zone|status)"),
    ("visit_information", "", r"visit|access|check|go to",
     r"(?:(?:wildfire |disaster |fire |recovery |relief |compensation |insurance |program |resources?|SBA |FEMA |official |"
     r"California Department of Insurance['’]s |postal service online at the USPS )+)(?: ?web ?page| ?website| ?page| ?portal)"),
    ("debris_inquiry", "", r"contact|call", r"(?:Los Angeles|LA) County for (?:more )?information (?:on|about) (?:phase 2 )?debris removal"),
    ("debris_inquiry", "", r"find answers to", r"questions about (?:the )?(?:phase 2 )?debris removal (?:process|program)"
     r"(?= by (?:emailing inquiries to " + _MAIL + r"|contacting (?:local )?representatives at the Debris Removal Operations Center))"),
    ("visit_information", "", r"visit", r"(?:LA|Los Angeles) County (?:wildfire )?debris removal (?:website|page|portal)"),
    ("visit_information", "", r"visit", r"USACE (?:Los Angeles|LA) County (?:wildfire )?debris removal mission"),
    ("visit_information", "", r"visit", _SITE + r" for (?:up-to-date )?information on disaster recovery programs"
     r"(?:, important deadlines,? and how to apply for assistance)?"),
    ("mortgage_options", "", r"find|look for", r"(?:more )?information about forbearances and other mortgage[- ]relief options"),
    ("check_assistance", "", r"find out|check", r"whether (?:the Federal Emergency Management Agency \(FEMA\)|FEMA) is offering assistance in (?:your|their) area"),
    ("contact_program", "", r"call|contact|phone", _GROUP + r"(?:['’]s)? (?:customer service cent(?:er|re)|helpline|hotline|office)"),
    ("contact_program", "", r"email|e-mail", _MAIL + r"(?=\s+for (?:more )?information (?:on|about) (?:SBA|FEMA|disaster|fire|wildfire)\b)"),
    ("visit_pantry", "", r"visit|go to", r"(?:local )?food (?:pantry|bank)"),
    ("call_service", "", r"call", r"(?:1-[0-9]+-ASK-(?-i:[A-Z]+)|(?-i:[A-Z]+) (?:General |Emergency |Disaster )?(?:Hotline|helpline)"
     r"(?::\s*" + _NUMBER + r")?)"),
    ("clinic_appointment", "", r"apply by signing up for", r"clinic appointment"),
    ("inspect_ash", "", r"look for|check for", r"visible ash(?: or unusual residues on the soil surface)?"),
    ("inspect_damage", "", r"look for|check for", r"(?:obvious )?signs of fire and smoke damage"),
    ("review_guidance", "", r"read|review", r"(?:UC Cooperative Extension['’]s )?Produce Safety After Urban Wildfire guidance(?: document)?"),
    ("soil_treatment", "", r"use", r"soil amendments"),
    ("handle_materials", "", r"cover", r"bare (?:soil|areas?) with (?:wood chips?|grass clippings?|mulch|clean soil)(?:,? (?:and|or) (?:wood chips?|grass clippings?|mulch|clean soil))*"),
    ("follow_guidance", "", r"follow", r"steps outlined in the (?:LACDPH )?Swimming Pools After a Fire guidance"),
    ("inform_agency", "", r"keep", r"FEMA up[- ]to[- ]date with (?:any |the )?documents (?:they|you) receive from (?:their|your) insurance company"),
    ("update_application", "", r"update", r"application(?= should you receive an insurance (?:settlement|denial))"),
    ("submit_proof", "", r"submit|provide", r"proof of (?:your |their )?(?:water source|residency|address|ownership)"),
    ("hire_contractor", "", r"hire|use", r"(?:state[- ]|properly )?licensed contractor"),
    ("wear_protection", "K-R03-01", r"wear|put on", r"(?:protective |safety |leather |heavy[- ]duty |work )*(?:shoes|boots|goggles|gloves|masks|respirators)"),
    ("avoid_ash", "", r"avoid", r"(?:contact with ash|scrubbing (?:dry )?ash|washing ash into storm drains|walking pets in ash[- ]covered areas|"
     r"root crops that grow in the soil|"
     r"using ash as (?:a |an )?(?:soil amendment|fertilizer)|disturbing (?:the )?soil)"),
    ("photograph", "", r"take photos? of", r"(?:rental )?(?:unit|apartment|home|property|electronics|furniture|belongings|damaged items)"),
    ("keep_receipts", "", r"keep|save", r"receipts(?! (?:for|from|during)\b)"),
    ("ask_appeal", "", r"ask", r"insurance company about the appeals process"),
    ("denial_reason", "", r"request|ask for", r"written copy of (?:their |the )?reason for denying (?:your |the )?claim"),
    ("apply", "", r"apply for", r"(?:FEMA |SBA |federal |emergency |disaster |individual |rental |housing )+(?:assistance|loans?|aid|grants?)"),
    ("protect_belongings", "", r"keep", r"irreplaceable items"),
    ("consult_source", "", r"consult", r"local (?:resources|agricultural extension offices) for (?:advice on )?erosion control"),
    ("wet_cleaning", "", r"use", r"wet cleaning methods"),
    ("check_support", "", r"check with|contact", r"(?:state and local|local|state) agencies for (?:grants|loans|assistance)"),
    ("submit_form", "", r"submit|send", r"(?:completed )?(?:ROE|right[- ]of[- ]entry(?: \(ROE\))?) form"),
    ("contact_landlord", "", r"contact|notify", r"landlord"),
    ("request_repairs", "", r"request|ask for", r"urgent repairs"),
    ("request_relief", "", r"request|apply for|ask for", r"(?:additional |mortgage )?forbearance"),
    ("contractor_license", "", r"look up|verify|check", r"contractor(?:['’]s)? licen[cs]e(?: number| status)?"),
    ("protect_documents", "", r"use", r"fireproof safes? to store (?:vital |important )?documents"),
]
_PATTERNS = [(op, core, re.compile(r"\b(?P<v>" + verb + r")\s+" + _DET + r"(?P<o>" + obj + r")\b", re.I))
             for op, core, verb, obj in _FORMS]

# 名词清单、陈述性被动和机构自身义务。须核对整句，防止切分后的片段貌似句首命令。
_DESCRIPTION = re.compile(r"^\s*complete details (?:of|about|for|on)\b[^;!?]*?\bare (?:outlined|provided|available|listed)\b", re.I)
_INVENTORY = re.compile(r"^\s*(?:supplies|items|kits) include\b[^;.!?]*?\bclean[- ]up kits?\b", re.I)
_COMPANY = re.compile(r"^\s*(?:any|the|each|every|an?) (?:insurance company|insurer|agency|contractor) "
                      r"(?:with questions (?:about|regarding) [^;.!?]+? )?(?:should|must|can|may) (?:contact|call|email)\b", re.I)
_PURPOSE = re.compile(r"^\s*(?:for (?:more )?information(?: (?:on|about) [^,;!?]+)?|for (?:larger |home )?repairs|to obtain a Water Availability Letter|to (?:learn more|get help)"
                      r"(?: and (?:file|submit) a claim)?),\s*(?:please\s+)?$", re.I)
_EXCLUDE = re.compile(r"\b(?:should have|was going to|did not|need not|no need to|might|could|used to|"
                      r"has stopped|had to|in order to|pretend|suppose|didn['’]t|isn['’]t|can['’]t)\b", re.I)
_CONJ = re.compile(r"\s*(?:,\s*)?(?P<link>or|and)\s+", re.I)
_PHONE = re.compile(r"\s+at\s+" + _NUMBER, re.I)
_ALSO = re.compile(r"\s+\(" + _NUMBER + r"\)", re.I)
# 没有完整地点名称时，保留地点用法，不能把公路名认作查封路的对象。
_PLACE = re.compile(
    r"\s+(?:(?:through|at) (?:a |the )?\**checkpoint\**(?: located)? at|located at)"
    r"\s+\**\d+[a-z]?(?:\s+(?-i:[A-Z][a-z'-]*))*\s+(?:highway|road|drive|street|avenue|boulevard)\b", re.I)
_PIER = re.compile(
    r"\s+located at (?:the )?(?-i:[A-Z][a-z'-]*) Pier \(\d+\s+(?:(?-i:[A-Z][a-z'-]*)\s+)*Highway\b", re.I)
_CONTACT = re.compile(
    r"\s+by emailing inquiries to " + _MAIL + r"(?: or by contacting local representatives at the Debris Removal Operations Center)?", re.I)
# 举例只接受紧接明示对象、可独立辨认的成分。不从清单借另一个行动或对象。
_EXAMPLES = {
    "submit_proof": re.compile(r",\s*such as (?:a )?utility bill\b", re.I),
    "protect_documents": re.compile(r",\s*such as identification\b", re.I),
    "wet_cleaning": re.compile(r",\s*such as (?:gently )?hosing down and cleaning (?:outdoor )?areas,\s*(?:outdoor )?furniture\b", re.I),
    "protect_belongings": re.compile(r",\s*such as family heirlooms, in a location that is easy to access during an evacuation\b", re.I),
}
_ASSUMPTION = re.compile(
    r"^\s*if (?:you|residents|households) (?:need|plan|want|choose) to [^,;.!?]+(?=,\s*(?:please\s+)?"
    r"(?:consider|wear|use|avoid|contact|call|keep|take|check|follow|stay|leave)\b)", re.I)
_TRACK = re.compile(
    r"^\s*if you applied for FEMA assistance,\s*it(?:['’]s| is) important to stay in touch with FEMA to "
    r"track and\s+", re.I)
_VAGUE = re.compile(r"^\s*(?:don['’]t|do not) be (?:the |a )?victim of (?:a )?scam[.!\s]*$", re.I)
_INSPECTION = re.compile(r"^\s*walk (?:the )?exterior of (?:your |the )?home and\s+", re.I)
_SOIL = re.compile(r"^\s*if you(?:['’]re| are) concerned about soil contamination, consider testing it for contamination and\s+", re.I)
_COVER = re.compile(r"^\s*plant (?:fire[- ]resistant )?vegetation and\s+", re.I)
_IF_PAYMENT = re.compile(r"should you receive an insurance (?:settlement|denial)(?: or denial)?", re.I)


_DURING = re.compile(r"^\s*during (?:smoky or dusty|smoky|dusty) conditions(?=,\s*)", re.I)
_CENTER = re.compile(
    r"^\s*at (?:a |the )?disaster recovery cent(?:er|re),\s*residents(?: and business owners)? (?:may|can)\s+", re.I)


def _licensed(sentence, start, op=None):
    head = sentence[:start]
    if op in {"decline_cleanup", "join_cleanup", "choose_cleanup"}:
        head = re.sub(r"\b(?:choose|decide|have the option) to\s+$", "", head, flags=re.I)
    mark = relations.authority(head)
    if mark is not None:
        return mark
    if op == "close_windows" and (m := _DURING.match(head)) and head[m.end():].strip() == ",":
        return m.start(), "do"
    if op == "visit_information" and re.fullmatch(
            r"\s*for (?:more )?resources related to insurance, including Tips for Wildfire Claimants,\s*", head, re.I):
        return 0, "do"
    if op == "request_relief" and re.fullmatch(r"\s*(?:impacted |affected )?borrowers (?:may|can)\s+", head, re.I):
        return 0, "do"
    if op == "inspect_damage" and _INSPECTION.fullmatch(head):
        return 0, "do"
    if op == "avoid_ash" and _SOIL.fullmatch(head):
        return 0, "do"
    if op == "apply" and _CENTER.fullmatch(head):
        return 0, "do"
    if op == "clinic_appointment" and re.fullmatch(r"\s*workers (?:may|can)\s+", head, re.I):
        return 0, "do"
    if op == "call_service" and re.fullmatch(
            r"\s*for (?:more )?information about postal products and services,\s*customers (?:can|may)\s+", head, re.I):
        return 0, "do"
    if re.fullmatch(r"\s*(?:\*+)?avoid health hazards:\s*(?:\*+)?\s*", head, re.I):
        return 0, "do"
    if _PURPOSE.fullmatch(head):
        return 0, "do"
    return None


_EXIT = re.compile(
    r"\b(?:evacuate|flee|leave(?=\s+(?:immediately|now)))\b"
    r"(?=\s*(?:(?:now|immediately|promptly|at once)\b\s*)?(?:$|[.!,”’]|if\b|when\b|before\b|as soon as\b))", re.I)


def _choices(sentence):
    # 只给直接支配的选择继承语气。只有两项都可核实，才能跨并列连词。
    # 撤离可以独立表达。时间副词、命令生效或报道标题都不能填成宾语。
    for hit in _EXIT.finditer(sentence):
        grant = _licensed(sentence, hit.start())
        if grant and grant[1] == "do" and (hit.group().lower() != "leave" or re.search(
                r"\b(?:evacuat\w*|wildfires?|burn areas?|flood\w*|debris flows?)\b", sentence, re.I)):
            yield Reading("evacuate", "K-R01-01", hit.span(), None, (grant[0], hit.end()), grant[1])
    found = sorted(((m.start(), m.end(), op, core, m) for op, core, rx in _PATTERNS
                    for m in rx.finditer(sentence)), key=lambda x: x[:4])
    leads = defaultdict(list)
    for start, end, op, core, hit in found:
        grant = _licensed(sentence, start, op)
        alt, supporting = None, []
        if not grant and op == "handle_materials" and _COVER.fullmatch(sentence, 0, start):
            grant = 0, "do"
        if not grant and op == "update_application" and _TRACK.fullmatch(sentence, 0, start):
            grant = 0, "do"
        if not grant:
            eligible = [(prev, join) for prev, join, target in leads.get(start, []) if target in (op, None)]
            if len(eligible) != 1:
                continue
            lead, join = eligible[0]
            grant = lead.cue[0], "do"
            supporting.append(lead.cue)
            if join["link"].lower() == "or":
                alt = join.span("link")
        left, direction = grant
        if op == "avoid_ash":
            if direction != "do":
                continue
            direction = "avoid"
        if op == "update_application" and (condition := _IF_PAYMENT.match(sentence, end+1)):
            supporting.append(condition.span())
        if op in {"check_in", "reentry"} and (place := _PLACE.match(sentence, end) or _PIER.match(sentence, end)):
            supporting.append(place.span())
        if op == "debris_inquiry" and (route := _CONTACT.match(sentence, end)):
            supporting.append(route.span())
        if op in _EXAMPLES and (example := _EXAMPLES[op].match(sentence, end)):
            supporting.append(example.span())
        item = Reading(op, core or None, hit.span("v"), hit.span("o"), (left, end),
                       direction, alt, tuple(supporting))
        if item.direction == "do":
            if join := _CONJ.match(sentence, end):
                leads[join.end()].append((item, join, None))
            # 只有词法上连续的并列动作才继承语气。允许紧随咨询渠道的电话号码。
            for source, target, number in (("contact_program", "contact_program", _PHONE),
                                           ("call_service", "visit_information", _ALSO)):
                if op == source and (phone := number.match(sentence, end)):
                    if join := _CONJ.match(sentence, phone.end()):
                        leads[join.end()].append((item, join, target))
        yield item


# 原位置可以落在动作、对象或明确归于本项的用途、地点或条件上。
def _attach(p, anchor, orig):
    if p.operation == "apply" and anchor[1] <= p.verb[0] and _CENTER.fullmatch(orig, 0, p.verb[0]):
        return True
    if p.verb[0] <= anchor[0] < anchor[1] <= p.end:
        return True
    if any(loc[0] <= anchor[0] < anchor[1] <= loc[1] for loc in p.support if loc[0] >= p.end):
        return True
    # 前置用途必须直接修饰本条。返区路径中的地址保留为支持位置。
    return (p.operation in {"visit_pantry", "call_service"} and anchor[1] <= p.verb[0] and bool(re.fullmatch(
        r"\s*for (?:food assistance|more information about postal products and services),\s*(?:people|customers) (?:can|may)\s+",
        orig[:p.verb[0]], re.I)))


_ROLE = re.compile(r"\b(?:as (?:an? |the )?(?:contractor|business owner|employer|landlord)|"
                   r"(?:your|their|the) (?:customers?|employees?|staff|business|tenants?|clients?))\b", re.I)


def _scope(item, row, offset):
    """检查原来的分句和直接支配它的指引。别的任务单独存在的模态词不传到本项。"""
    start, end = (v-offset for v in row["clause"])
    if item:
        start = min(start, item.cue[0])
        end = max(end, item.cue[1])
    return start, end


def _conflict(item, row, sentence, offset):
    a, b = _scope(item, row, offset)
    local = sentence[a:b]
    if item and item.operation == "check_assistance":
        # 查询的内容可以是一个尚未解决的问题。保留外部反问、撤回和时效信号。
        local = sentence[a:item.obj[0]] + sentence[item.end:b]
    return bool(relations.dispute(local) or _EXCLUDE.search(local) or _ROLE.search(local))


_FORMS_IN_TEXT = re.compile(r"\b" + base.ACTION + r"\b", re.I)


def _review_positions(row, sentence, offset):
    """保留可供复读的原位置。候选动词和支配前缀都不构成已确认的动宾对。"""
    a, b = (x-offset for x in row["clause"])
    positions, governed, clipped = [], [], []
    for hit in _FORMS_IN_TEXT.finditer(sentence[a:b]):
        pos = g._span(offset+a, hit.span())
        positions.append(pos)
        left = pos[0]-offset
        mark = relations.authority(sentence[:left])
        if mark is not None:
            governed.append([offset+mark[0], pos[1]])
        elif relations.authority(sentence[a:left]) is not None:
            clipped.append([offset+a, pos[1]])
    row["review_basis"] = "machine_link"
    row["verb_candidates"] = positions
    row["directive_candidates"] = governed
    row["part_only_candidates"] = clipped
    row["condition_cues"] = relations.conditions(sentence, offset)


def _flag(row, code):
    g._hold(row, code, {"A"})
    row.update(core=None, patterns=[], frame="", topic="pending", obj=None)
    row["review_fields"] = sorted(set(row.get("review_fields", [])) | {"action_link"})


def _apply(row, item, sentence, offset):
    if item.direction != row["direction"]:
        _flag(row, "direction_scope")
        row["direction"] = "pending"
        return
    a, b = _scope(item, row, offset)
    old_core = row["core"]
    row.update(operation=item.operation, rule="A." + item.operation, core=item.core, step=None,
               start=offset + item.verb[0], end=offset + item.end, verb=g._span(offset, item.verb),
               obj=g._span(offset, item.obj), cue=g._span(offset, item.cue),
               condition_cues=relations.conditions(sentence[a:b], offset+a))
    if item.operation == "close_windows" and (during := _DURING.match(sentence)):
        row["condition_cues"].insert(0, g._span(offset, during.span()))
    if item.operation == "handle_materials":
        a, b = row["clause"]
        row["clause"] = [min(a, row["start"]), max(b, row["end"])]
    if item.operation == "photograph" and sentence[item.end:].lstrip().startswith(","):
        row["review_fields"] = sorted(set(row.get("review_fields", [])) | {"object_list"})
    if old_core != item.core:
        row.update(frame="", patterns=[])
    if not item.core:
        row["topic"] = "pending"
        row["review_fields"] = sorted(set(row.get("review_fields", [])) | {"topic"})
    if item.operation == "update_application":
        q = _IF_PAYMENT.match(sentence, item.end+1)
        if q:
            row["condition_cues"].append(g._span(offset, q.span()))
    if item.alternative:
        row["alternative_cue"] = g._span(offset, item.alternative)
    support = {tuple(v) for v in row.get("support", [])}
    support.update(tuple(g._span(offset, v)) for v in item.support)
    row["support"] = list(map(list, sorted(support)))


def review(text, sentence, offset, rows):
    evidence.review(text, sentence, offset, rows)
    targets = [r for r in rows if r["kind"] == "A" and r["rule"] == "A.context" and not r.get("verb")]
    if not targets:
        return
    choices = list(_choices(sentence))
    # 所有候选都要参与竞争。多解行本身不能进入肯定，也不能释放它占用的候选动词。
    spans = [(r["verb"][0]-offset, r["verb"][1]-offset) for r in rows if r.get("verb")]
    decisions = []
    for row in targets:
        a, b = row["clause"]
        anchor = row["start"]-offset, row["end"]-offset
        # 只通过原有定位连接同一动作。若切句恰好切开物资并列项，需有完整的前导动词和列表。
        matches = [p for p in choices if (p.obj is not None or row["core"] == p.core) and (
            a <= p.verb[0]+offset < p.end+offset <= b
            or (p.operation == "handle_materials" and p.obj[0] <= anchor[0] < anchor[1] <= p.end)
        ) and _attach(p, anchor, sentence)]
        spans.extend({p.verb for p in matches})
        decisions.append(matches)
    starts = sorted(x for x, _ in spans)
    ends = sorted(y for _, y in spans)

    def unique(span):
        # 有交叠的半开区间数。端点相接不算，自己的候选也在分母中。
        a, b = span
        return bisect_left(starts, b) - bisect_right(ends, a) == 1

    condition = _ASSUMPTION.match(sentence)
    for row, matches in zip(targets, decisions):
        item = matches[0] if len(matches) == 1 else None
        row["candidate_span"] = [row["start"], row["end"]]
        if (company := _COMPANY.match(sentence)) and row["clause"][0] == offset and row["end"] <= offset + company.end():
            row.update(kind="B", rule="B.organization", step=None)
        elif _VAGUE.fullmatch(sentence):
            row.update(kind="X", rule="X.vague", step=None)
        elif _conflict(item, row, sentence, offset):
            _flag(row, "scope")
        elif condition and offset + condition.start() <= row["start"] < row["end"] <= offset + condition.end():
            row.update(kind="X", rule="X.condition_only", scope_source=g._span(offset, condition.span()), step=None)
        elif item and unique(item.verb):
            _apply(row, item, sentence, offset)
        elif matches:
            _flag(row, "anchor")
        elif (_DESCRIPTION.match(sentence) or _INVENTORY.match(sentence)) and not choices and not re.search(
                r"\b(?:and|but|so) (?:you|residents?|please|visit|call|check|wear|submit|apply)\b", sentence, re.I):
            row.update(kind="X", rule="X.description", step=None)
        else:
            _flag(row, "action_link")
        if row["kind"] == "U":
            _review_positions(row, sentence, offset)
        elif row["kind"] in {"X", "B"}:
            row.update(core=None, frame="", patterns=[], obj=None)
