"""E.3 的具体动作。限定执行者、句法关系和对象，不按核心编号整类放行。"""
import re
from dataclasses import dataclass

from .modern import _r10 as base

_PERSON = (
    r"\b(?:you|residents?|survivors?|evacuees?|families|households?|tenants?|renters?|"
    r"claimants?|consumers?|policyholders?|homeowners?|property owners?|pet owners?|"
    r"individuals?|Californians|parents?|people|applicants?)\b"
)
_OPTION = (
    r"(?:can|may|must|should|need to|have to|will need to|(?:will be|are|is) "
    r"(?:able|allowed|advised|encouraged|invited|asked|required|urged|told) to)"
)
_QUALIFIER = (
    r"(?:seeking re[- ]?entry|(?:affected|impacted|displaced) by (?:the |these |recent |disastrous |"
    r"Eaton |Palisades |Los Angeles |LA |and )*(?:wild)?fires?|"
    r"who (?:believe|think|suspect) (?:that )?(?:their |a |the |smoke |fire |damage |insurance |property )*"
    r"claims? (?:was |were |has been |have been )?(?:unfairly )?(?:denied|delayed)(?: or delayed)?|"
    r"who wish to preserve (?:specific )?hazardous trees|"
    r"whose landlords? (?:have |has |are |is )?(?:withheld|withholding|kept) (?:their |a |the )?(?:security )?deposits?)"
)
_WHO = re.compile(
    _PERSON + r"(?:\s+" + _QUALIFIER + r")?\s+(?:(?:also|now|still)\s+)?" + _OPTION
    + r"\s+(?:(?:also|now|still|immediately|directly)\s+)*$", re.I)
_REQUEST = re.compile(
    r"\b(?:asks?|asking|urges?|urging|warns?|warning|advises?|advising|encourages?|encouraging|"
    r"instructs?|instructing|reminds?|reminding|tells?|telling|orders?|ordering)\s+"
    r"(?:the |all |affected |displaced |local |eligible |remaining |impacted )*" + _PERSON
    + r"(?: in (?:the )?(?:targeted |affected |burn |evacuation |high[- ]risk )*(?:areas|zones)"
    r"(?: at[- ]risk for (?:potential )?(?:mud and )?debris flows)?)?\s+to\s+(?:immediately\s+)?$", re.I)
_COMMAND = re.compile(
    r"""^\s*(?:[“‘"'•*–—-]\s*|\d+[.)]\s*)*(?:(?:if|when|before|after|once|unless|until)\b[^,;!?]+,\s*)?"""
    r"(?:(?:please|also|always|now|then|first|be sure to|remember to|make sure to|"
    r"it is important to|it.s important to)\s+)*$", re.I)
_NEG = re.compile(r"\b(?:not|never|do not|don.t|refrain from|avoid)\s+$", re.I)
_CONDITION = re.compile(r"\b(?:if|unless|when|once|before|until|after|only when|as soon as(?! possible)|"
                        r"who (?:believe|suspect|think)|whose landlord)\b[^,;.!?]*", re.I)
_WISH = re.compile(r"\bwho (?:wish|want|need) to\b[^,;.!?]*?(?=\s+(?:must|should|can|may|are|will)\b)", re.I)
_AMBIGUOUS = re.compile(
    r"[?？]|\b(?:whether|no longer|cannot|can not|may not|might|could have|would have|had to|used to|"
    r"not (?:clear|sure|known|true|advised|allowed|permitted)|unable to|"
    r"(?:does|do|did|can) not (?:ask|urge|advise|instruct|encourage|recommend)|"
    r"(?:was|were|previously|formerly|stopped|quit|not|never|no longer|would be|had been) "
    r"(?:also |still |publicly )?(?:asking|urging|inviting|warning|instructing|recommending|advising|encouraging)|"
    r"(?:could|would|may|will|might|used to|plan to|plans to|promised to) "
    r"(?:ask|urge|advise|instruct|encourage|recommend)|"
    r"said (?:that )?(?:last|in the past)|last (?:month|week|year)|previously|"
    r"false|misleading|rumou?rs?|den(?:y|ied|ies) that|if approved|if passed|"
    r"(?:may|might|could) be (?:asked|allowed|advised|required|urged)|"
    r"(?:is|was) (?:it |still )?(?:possible|unclear)|"
    r"(?:don.t|do not|should not|never) (?:forget|wait|fail|delay|hesitate|neglect))\b", re.I)
_INSTITUTION = re.compile(
    r"\b(?:company|agency|business|commercial|school|store|restaurant|shop|utility|"
    r"government|county|city|insurance|loan|corporate|professional)\s+$", re.I)


def authority(prefix):
    """返回直接支配行为的指引位置及方向。只从确切前缀识别祈使、明示选项或要求。"""
    q = _NEG.search(prefix)
    lead = prefix[:q.start()] if q else prefix
    lead = lead.rstrip('“"‘')
    m = _WHO.search(lead) or _REQUEST.search(lead) or _COMMAND.fullmatch(lead)
    if not m or _INSTITUTION.search(lead[:m.start()]):
        return None
    if re.search(r"\b(?:whether|if|unless|until|when|why|because|wonder if|know if|deny|denied|not sure|not|"
                 r"how long|how much time|how many (?:days|months|weeks)|find out how|ask how)\s+$",
                 lead[:m.start()], re.I):
        return None
    return m.start(), "avoid" if q else "do"


def dispute(s):
    return bool(_AMBIGUOUS.search(s) or base.has(base.REMOVED, s)
                or base.has(base.CLOSED, s) or base.has(base.PROPOSE, s))


def addressed(clause, action):
    """复核已有 A 的指引证据。条件后和信息目的后的祈使句不只靠标点或渠道。"""
    for m in re.finditer(r"\b" + action + r"\b", clause, re.I):
        if authority(clause[:m.start()]):
            return True
    return bool(re.search(
        r"(?:^|\b(?:for|to)\s+[^;!?]+,\s*)(?:please\s+)?(?:call|visit|dial|contact|go to)\s+"
        r"(?:https?:|www\.|[a-z0-9.-]+\.(?:gov|us|com|org|net)\b|[\d(])", clause, re.I))


@dataclass(frozen=True)
class Rule:
    key: str
    core: str
    verb: str
    target: str
    context: str = ""
    restriction: str = ""


_DET = r"(?:a |an |any |their |the |your |this |these |our |his |her )*"
_CLAIM = r"(?:original |existing |previous |property |home |insurance |fire |smoke |damage |homeowners? )*claims?"
_ISSUE = (
    r"\b(?:(?:security |rental )deposits?|landlord[-– ]tenant (?:issues?|disputes?)|"
    r"(?:insurance|smoke damage|fire) claims?|evictions?|unlawful detainer|rent disputes?|"
    r"(?:fire|wildfire) (?:losses|damage)|FEMA grants?)\b"
)
_LOSS = (
    r"\b(?:(?:wild)?fire[- ](?:related[- ])?(?:property |home |smoke )?(?:loss(?:es)?|damage|claims?)|"
    r"(?:loss(?:es)?|damage|claims?) (?:from|due to|caused by|after|in) (?:the )?(?:wild)?fires?|"
    r"(?:smoke damage|insurance) claims?|(?:an )?insurance provider|price gouging|"
    r"(?:the )?unauthorized practice of law|attorney misconduct|"
    r"(?:private )?contractors? (?:are |were )?hauling debris|"
    r"claims? (?:was |were |is |has been )?(?:unfairly )?"
    r"(?:denied|delayed|mishandled)|claim decision reviewed)\b"
)
INSURANCE = r"\b(?:insur\w*|policyholders?|adjusters?|coverage|homeowners? claims?|claims? representatives?)\b"
_ASH = r"\b(?:ash(?:es)?|smoke|fire[- ]damaged|burned|soot|wildfire|toxic|contaminat\w*)\b"
_WATER = r"\b(?:water|plumbing|faucets?|pipes?|aerators?|ice[- ]?makers?|ice[- ]?maker bins?|drinking)\b"
_HAZARD = r"\b(?:evacuat\w*|burn (?:areas?|scars?)|mudslides?|debris flows?|flood\w*|wildfires?|stormwater)\b"
# 一个规则只改它能证明的动作。空核心表示旧核心名称会暗示未经证实的阶段或主题。
_RULES = [
    Rule("legal_help", "K-R09-04", r"seek|request|obtain|get|find|ask for|look for|apply for",
         r"(?:free |low[- ]cost )?legal (?:aid|help|advice|counsel|assistance|services?|consultation)", _ISSUE),
    Rule("complaint", "", r"file|lodge|make|register|submit|send", r"(?:formal )?complaints?", _LOSS),
    Rule("review_request", "K-R05-05", r"file|submit", r"request for assistance",
         r"\b(?:claim decision|insurance (?:dispute|claim)|denied claim)\b"),
    Rule("reopen_claim", "", r"re[-‐‑ ]?open", _CLAIM, INSURANCE),
    Rule("amend_claim", "", r"amend", _CLAIM, INSURANCE),
    Rule("supplement_claim", "", r"supplement", _CLAIM, INSURANCE),
    Rule("revive_claim", "", r"revive", _CLAIM, INSURANCE),
    Rule("ask_inventory_time", "K-R05-03", r"ask",
         r"(?:insurance (?:company|adjuster)|adjuster|insurer) how (?:long|much time) "
         r"(?:you|they) have to (?:file|submit|send) (?:this |the |your |their )?(?:inventory|list)(?: list)?"),
    Rule("submit_inventory", "", r"send|submit|upload|mail|file",
         r"(?:complete |itemized |detailed |personal property |property |damage |loss |contents )*"
         r"(?:inventory|inventories|list of (?:damaged|lost|destroyed) (?:items|property))", INSURANCE),
    Rule("pet_supplies", "K-R14-01", r"pick up|obtain|collect|request|reserve",
         r"(?:free )?(?:pet|cat|dog|animal) (?:food|supplies)"),
    Rule("pet_boarding", "K-R14-01", r"obtain|request|arrange|seek|reserve",
         r"(?:emergency |temporary |free )?(?:(?:animal|pet|dog|cat) boarding|boarding for (?:your |their )?pets?)"),
    Rule("vet_care", "K-R14-01", r"seek|obtain|request|arrange", r"(?:emergency )?veterinary (?:care|assistance)"),
    Rule("entry_pass", "K-R02-02", r"get|obtain|pick up|collect|show|present|display|apply for|request|carry",
         r"(?:resident[- ]only |resident |vehicle )?(?:access|re[- ]?entry|entry) pass(?:es)?",
         r"\b(?:re[- ]?entry|enter|return\w*|checkpoints?|roadblocks?|residents?|homeowners?)\b"),
    Rule("prepare_kit", "K-R01-07", r"pack|prepare|assemble|gather|put together|build|stock|restock|update",
         r"(?:go[- ](?:bag|kit)s?|(?:evacuation|emergency|disaster)(?: suppl(?:y|ies))? (?:bag|kit)s?)"),
    Rule("provide_id", "K-R02-02", r"show|provide|present|bring",
         r"(?:proof of residenc[ey]|identification|photo ID)",
         r"\b(?:re[- ]?entry|return\w*|checkpoints?|roadblocks?)\b"),
    Rule("prepare_to_leave", "K-R01-01", r"be prepared|be ready|prepare|get ready",
         r"to (?:leave|evacuate)(?: immediately)?", _HAZARD),
    Rule("evacuate", "K-R01-01", r"evacuate", r"(?:immediately|now|before the rain starts|when ordered)", _HAZARD),
    Rule("heed_evacuation", "K-R01-01", r"follow|heed|obey|comply with",
         r"(?:all |local |official )*evacuation (?:orders?|warnings?|notices?|instructions?)"),
    Rule("move_to_safety", "K-R01-06", r"move|keep|remove",
         r"(?:trash cans and )?(?:vehicles?|cars?|trash cans|bins) "
         r"(?:to higher ground|off (?:the )?(?:road|street)|from (?:the )?(?:road|street))", _HAZARD),
    Rule("hire_debris", "K-R04-02", r"hire|retain|engage",
         r"(?:qualified |certified |licensed |private |specialized |approved )*contractors? to "
         r"(?:remove|clear|haul away|clean up) (?:structural |fire |wildfire |burned )*debris"),
    Rule("opt_out", "K-R04-02", r"opt[- ]out of|withdraw from",
         r"(?:county |government[- ](?:run |funded )?|federal |private |public |fire |debris |cleanup |removal )+"
         r"(?:program|process)", r"\b(?:debris|cleanup|right of entry)\b"),
    Rule("debris", "K-R04-02", r"remove|clear|haul away|move|clean up|dump|bulldoze|scrape",
         r"(?:structural |wildfire |fire |burned |hazardous |ash and )*debris", _ASH + r"|\bfire debris\b", "avoid"),
    Rule("cover_damage", "K-R05-09", r"board up|tarp|cover|patch|seal|place tarps? over",
         r"(?:damaged |broken |exposed )+(?:roofs?|openings?|windows?|doors?|walls?)", INSURANCE),
    Rule("hire_testing", "K-R03-03", r"hire|retain",
         r"(?:qualified |licensed |certified |environmental )+(?:professionals?|consultants?|contractors?) to "
         r"(?:conduct testing for|test (?:the property )?for|assess (?:the|your) property for) "
         r"(?:asbestos|lead|contaminants?|smoke|ash)"),
    Rule("inspect_home", "K-R03-03", r"check|assess|inspect|examine",
         r"(?:house|home|residence|apartment|indoor surfaces?) for (?:visible |signs of )*(?:damage|ash|soot|smoke)", _ASH),
    Rule("keep_children_away", "K-R03-10", r"let|allow",
         r"(?:young )?children (?:to )?(?:play in or with|play (?:with|in)|touch|handle) "
         r"(?:items covered (?:by|in|with) )?(?:ash|soot|fire debris)", "", "avoid"),
    Rule("food_exposure", "K-R03-09", r"eat|drink|consume|taste|serve|use|cook",
         r"(?:exposed |smoke[- ]damaged |contaminated |refrigerated |spoiled )*(?:food|produce|vegetables|fruit|leftovers)",
         _ASH + r"|\b(?:spoiled|power outage)\b", "avoid"),
    Rule("tree_waiver", "K-R04-01", r"complete|sign|submit", r"waiver of hazardous tree removal form"),
    Rule("fire_debris_contact", "K-R04-03", r"call|contact", r"fire debris hotline"),
    Rule("entry_form", "K-R04-01", r"submit|sign|complete|fill out|file",
         r"(?:right[- ]of[- ]entry(?:\s*\(ROE\))?|ROE) forms?"),
    Rule("clean_plumbing", "K-R03-05", r"clean|inspect|check|sanitize|disinfect",
         r"(?:(?:water|faucet|refrigerator) filters?|(?:faucet )?aerators?|"
         r"faucet screens?|plumbing fixtures?|water softeners?)"),
    Rule("remove_plumbing", "K-R03-05", r"replace|change|remove",
         r"(?:(?:water|faucet|refrigerator) filters?|(?:faucet )?aerators?|faucet screens?)"),
    Rule("flush_plumbing", "K-R03-05", r"flush|flush out",
         r"(?:outside |household |indoor |internal |home |hot |cold |water )*(?:pipes?|plumbing|water lines?|"
         r"faucets?|taps?|cold water|hot water)"),
    Rule("run_water", "K-R03-05", r"run|open",
         r"(?:all |each |every |outdoor |external |hot[- ]water |cold[- ]water |hot |cold )*(?:faucets?|taps?)"),
    Rule("drain_tank", "K-R03-05", r"drain|empty",
         r"(?:hot |drinking[- ])?water (?:tanks?|heaters?)"),
    Rule("discard_ice", "K-R03-05", r"discard|empty|throw away|throw out|dump|toss",
         r"(?:all |stored |remaining |old |(?:\d+ |several )?(?:additional )?batch(?:es)? of )*"
         r"ice(?: cubes?| from (?:the |your |an )?(?:automatic )?ice[- ]?maker(?: bin)?|[- ]?maker bin)?"
         r"(?! (?:cream|pack|agent)\b)", _WATER),
    Rule("clean_surface", "K-R03-02", r"wipe(?: down| off)?|clean|(?:damp |wet )?mop|vacuum",
         r"(?:indoor |hard |outdoor )?(?:floors?|surfaces?|walls?|windowsills?|furniture|counters?|carpets?)",
         _ASH + r"|\b(?:wet mop|damp cloth|HEPA)\b"),
    Rule("save_receipt", "", r"keep|retain|save|collect",
         r"(?:expense |repair |housing |lodging |rental |hotel |emergency )?receipts?"),
    Rule("fema_contact", "", r"call|contact", r"FEMA helpline"),
    Rule("borrow_device", "", r"borrow|check out",
         r"(?:laptops?|computers?|tablets?)", r"\b(?:disaster|recovery|fire|wildfire)\b"),
    Rule("pay_cash", "K-R13-02", r"pay", r"(?:in )?cash",
         r"\b(?:contractors?|contract|construction|repairs?|work|payments?)\b", "avoid"),
    Rule("file_claim", "K-R05-01", r"file|submit|report|start|open", _CLAIM, INSURANCE),
    Rule("appeal_fema", "K-R06-03", r"appeal", r"FEMA[’']s decision"),
    Rule("apply_fema", "K-R06-01", r"apply for", r"FEMA (?:individual |disaster )?assistance"),
]
_PATTERNS = [
    (r, re.compile(r"\b(?P<act>" + r.verb + r')\b[”’"]?\s+'
                   + _DET + r"(?P<obj>" + r.target + r")\b", re.I),
     re.compile(r.context, re.I) if r.context else None)
    for r in _RULES
]

_NEXT = re.compile(r"\b(?:but|however|instead|whereas|although|(?:and|or) (?:you|they|we|he|she|"
                   r"residents?|the county|officials?|file|contact|apply|visit|report|use|call|"
                   r"submit|seek|send|amend|reopen|pay|avoid|ask|check|register|"
                   r"(?:the |your )?insurers?|(?:the |your )?insurance (?:company|provider)))\b", re.I)
_PURPOSE = re.compile(
    r"^\s*,?\s*(?:on|about|concerning|over|regarding|for|against|related to|with|"
    r"if|when|in responding to|to address|because of|including|after|to dispute)\b", re.I)
_RECIPIENT = re.compile(
    r"\s*,?\s*(?:with|to)\s+(?:the |your |their )?(?P<agency>insurance (?:commissioner|department)|"
    r"(?:California )?(?:Department of Insurance|State Bar)|CDI|regulators?|insurer|"
    r"attorney general(?:[’']s office)?|police department|sheriff[’']s office)\b", re.I)


def _issues(s, rx, action):
    """只接受明确的前置条件、后置事项或列举项；其他句内共现不作自动补证。"""
    start, end = action.span()
    boundary = _NEXT.search(s, end)
    stop = boundary.start() if boundary else len(s)
    before, after = s[:start], s[end:stop]
    result = []
    if re.search(r"\b(?:if|when|whose|who (?:believe|suspect|think))\b", before, re.I):
        for m in rx.finditer(before):
            if not _NEXT.search(before[m.end():]):
                result.append(m.span())
    if _PURPOSE.match(after):
        result.extend(m.span() for m in rx.finditer(s, end, stop))
    return result


def _context(s, rx, action):
    """只在同一任务内定位上下文。一个保险词不能把另一个分句中的索赔指为保险理赔。"""
    if not rx:
        return []
    a = max((m.end() for m in _NEXT.finditer(s, 0, action.start())), default=0)
    stop = _NEXT.search(s, action.end())
    b = stop.start() if stop else len(s)
    m = rx.search(s, a, b)
    return [m.span()] if m else []


def _complaint_roles(s, action, issues):
    """受理者须与投诉或投诉事项直接相连。网址和被投诉者不能自动补受理机构。"""
    a = action.end()
    after = re.compile(r"\s+against\s+((?:the |an? |your )?(?:service|insurer|"
                       r"contractor|landlord|insurance provider))\b", re.I).match(s, a)
    ends = [a] + [y for x,y in issues if x >= a] + ([after.end()] if after else [])
    recipient = next((hit for i in ends if (hit := _RECIPIENT.match(s, i))), None)
    return dict(recipient="stated" if recipient else "pending",
                recipient_span=recipient.span("agency") if recipient else None,
                against_span=after.span(1) if after else None, topic="pending",
                review_fields=["topic"] + ([] if recipient else ["recipient"]))


def candidates(s):
    """仅输出确有支配关系的动宾。使用原始偏移，不能把前文的条件对象借给另一动词。"""
    for spec, pattern, extra in _PATTERNS:
        for match in pattern.finditer(s):
            lead = authority(s[:match.start()])
            if not lead:
                continue
            left, direction = lead
            if spec.restriction and direction != spec.restriction:
                continue
            matters = spec.key in {"legal_help", "complaint", "review_request"}
            links = _issues(s, extra, match) if matters else _context(s, extra, match)
            if extra and not links and spec.key not in {
                "reopen_claim", "amend_claim", "revive_claim", "supplement_claim",
                "submit_inventory", "legal_help", "complaint"
            }:
                continue
            if spec.key == "entry_pass" and re.search(
                    r"\b(?:contractors?|workers?|law enforcement|reporters?|media)\b", s, re.I):
                if not re.search(r"\b(?:residents?|homeowners?|evacuees?)\b", s, re.I):
                    continue
            if spec.key in {"file_claim", "submit_inventory", "reopen_claim", "revive_claim",
                            "amend_claim", "supplement_claim"}:
                # 只给保险归属明确的动宾自动通道。同句另有理赔项目时不任意选择。
                if re.search(r"\b(?:FEMA|Edison|SCE|compensation program|lawsuit|court)\b", s, re.I):
                    if spec.key == "file_claim":
                        continue
                    links = []
            result = dict(operation=spec.key, core=spec.core or None, direction=direction,
                          start=match.start(), end=match.end(), verb=match.span("act"), obj=match.span("obj"),
                          cue=(left, match.end()), context=links[0] if links else None,
                          pending=bool(extra and not links))
            if spec.key == "reopen_claim" and not links:
                # 额外损失是重开既有案件的具体事由，未指明保险方时不猜其项目。
                damage = re.search(r"\b(?:if|when) (?:(?:new|additional|further) (?:damage|losses) "
                                   r"(?:is|are) (?:found|discovered)|(?:you|they) (?:find|discover) "
                                   r"(?:new|additional|further) (?:damage|losses))(?: later)?,\s*$",
                                   s[:left], re.I)
                if damage:
                    result.update(pending=False, context=damage.span(), topic="pending", review_fields=["topic"])
            if spec.key == "save_receipt" and re.search(INSURANCE, s, re.I):
                result["related_core"] = "K-R05-02"
            if spec.key == "fema_contact":
                result["related_core"] = "K-R13-03" if re.search(r"\bfraud\b", s, re.I) else "K-R06-03"
            if spec.key in {"flush_plumbing", "run_water", "drain_tank", "discard_ice",
                            "clean_plumbing", "remove_plumbing"}:
                # 取消用水限制和仍然有效的清洗要求可能并存，不能据此前后补出另一项。
                if re.search(r"\b(?:gas (?:pipe|line)|ice cream|dry ice|air filter|HVAC|fire hose|"
                             r"ice agents?|frozen pipes?|fire hydrants?|oil tank)\b", s, re.I):
                    result["risk"] = True
            if matters:
                result["issues"] = links
            if spec.key == "legal_help":
                # 费用和办理方法不由旧核心的名称决定。
                low = re.match(r"low[- ]cost\b", match["obj"], re.I)
                free = re.match(r"free\b", match["obj"], re.I)
                result["fee"] = "low_cost" if low else "free" if free else "unconfirmed"
                result["channel"] = "unconfirmed"
                if not free:
                    # 旧核心名称含免费，费用未明或低价时只能保留为相关概念。
                    result["related_core"], result["core"] = result["core"], None
            if spec.key == "complaint":
                result.update(_complaint_roles(s, match, links))
            if spec.key in {"amend_claim", "revive_claim", "supplement_claim"}:
                # 目前的直接来源只指明额外损害后重开。其余词形不能直接借此定类。
                result["pending"] = True
            yield result


def conditions(sentence, offset):
    return sorted([[offset + m.start(), offset + m.end()]
                   for rule in (_CONDITION, _WISH) for m in rule.finditer(sentence)])


_NEW_SUBJECT = re.compile(
    r"^\s*(?:a|an|the|your|their)\s+(?:[a-z-]+\s+)*(?:engineer|landlord|insurer|contractor|"
    r"insurance company|city|county|agency|utility|company|department|manager)\s+"
    r"(?:must|shall|needs? to|is required to|will|can|should)\b", re.I)


def qualify(sentence, offset, rows):
    """保留重要的条件位置。跨过条件从句去借新主句主语作宾语的，撤销这对动宾。"""
    # 只落在投诉事项内部的机构词没有独立办理动作。原位置保留，便于比较。
    issues = [pos for row in rows if row.get("operation") == "complaint" for pos in row.get("issues", [])]
    if issues:
        for row in rows:
            if (row.get("core") == "K-R05-01" and row["kind"] in {"A", "U"} and not row.get("verb")
                    and any(x <= row["start"] < row["end"] <= y for x, y in issues)):
                row.update(kind="X", rule="X.issue_only", step=None)
                row.pop("possible", None)
    # 没有独立动宾的旧名词线索若完全落在当前对象内部，仍保留旧位置，不再提出另一任务。
    objects = [p["obj"] for p in rows if p.get("operation") and p.get("obj")]
    for row in rows:
        if (row["kind"] == "U" and row.get("prior_rule") == "U4" and not row.get("operation")
                and not row.get("support") and not row.get("verb") and not row.get("obj")
                and not row.get("frame") and not row.get("patterns")
                and any(x <= row["start"] < row["end"] <= y for x, y in objects)):
            row.update(kind="X", rule="X.embedded_object", step=None)
            row.pop("possible", None)
    # 委托检测的目的已经含在委托动作中，不把受托人的检测再算成住户自己检测。
    for task in rows:
        if task.get("operation") != "hire_testing" or task["kind"] != "A":
            continue
        for part in rows:
            if (part is not task and part["kind"] in {"A", "U"} and not part.get("operation")
                    and part.get("prior") != "S" and part["core"] == task["core"]
                    and task["obj"][0] <= part["start"] < part["end"] <= task["obj"][1]):
                part.update(kind="X", rule="X.embedded_task", step=None)
                part.pop("possible", None)
    lead = _CONDITION.match(sentence)
    if not lead or sentence[lead.end():lead.end()+1] != ",":
        return
    split = offset + lead.end()
    target = sentence[lead.end()+1:]
    subjects = bool(_NEW_SUBJECT.match(target))
    options = re.search(r"\bor\s+(?=(?:visit|contact|call|email|dial|submit|go to)\b)", target, re.I)
    for row in rows:
        if row["kind"] not in {"U", "A", "P", "S"}:
            continue
        if (subjects and row["kind"] in {"A", "U"} and not row.get("reader_confirmed")
                and row.get("possible", ["A"]) == ["A"] and row.get("prior") != "S"
                and row.get("verb") and row.get("obj")
                and row["verb"][1] <= split < row["obj"][0]):
            row.update(kind="U", rule="U.changed_actor", possible=["A"], step=None,
                       verb=None, obj=None, patterns=[], frame="")
        if row["start"] >= split or row["rule"] == "U.changed_actor":
            row.setdefault("condition_cues", [[offset, split]])
            if options and row["kind"] in {"A", "U"}:
                row["alternative_cue"] = [split + 1 + x for x in options.span()]


_CLAIM_PROGRAM = re.compile(
    r"\b(?P<who>eligible individuals(?: and businesses)?|residents|homeowners|individuals|claimants)"
    r" can (?P<act>submit|file) (?P<obj>claims?)\b[^.;!?]*?\b(?:through|under|with) "
    r"(?P<program>(?:(?:Southern California Edison|SCE|Edison)(?:[’']s)? )?"
    r"Wildfire Recovery Compensation Program)\b", re.I)
_COAST = re.compile(
    r"\bbeach users (?:should|must|are (?:also )?advised to) "
    r"(?:(?P<water>avoid (?:ocean )?water) and )?(?P<debris>stay away from "
    r"(?:any )?fire debris(?: or heavy ash)? on the (?:beach|sand))\b", re.I)


def joint(s):
    """同句共用指令。两个明确对象保留两处，居民归属未明不补受灾身份。"""
    for m in _CLAIM_PROGRAM.finditer(s):
        middle = s[m.end("obj"):m.start("program")]
        if _NEXT.search(middle) or re.search(
                r"\b(?:they|you|we|insurers?|officials?|businesses|instead|but|then|"
                r"(?:and|or) (?:[a-z-]+ )?(?:can|must|should|will|are))\b", middle, re.I):
            continue
        yield dict(operation="utility_claim", core="K-R09-06", start=m.start("act"), end=m.end("obj"),
                   verb=m.span("act"), obj=m.span("obj"), cue=m.span(), context=m.span("program"),
                   direction="do")
    for m in _COAST.finditer(s):
        for group, action in (("water", "coastal_water"), ("debris", "shore_debris")):
            if m[group]:
                i, j = m.span(group)
                p = i + len("avoid" if group == "water" else "stay away from")
                yield dict(operation=action, core="K-R03-13", start=i, end=j,
                           verb=(i, p), obj=(p + 1, j), cue=m.span(), context=None,
                           direction="avoid", audience_pending=True)
