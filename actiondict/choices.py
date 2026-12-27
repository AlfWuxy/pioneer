"""核对执行者、具体选择和指引的作用范围。保留旧版本供同篇比较。"""
import re

from . import evidence, grounding, guidance as g, participation as part, revision
from .grounding import annotate, links, mixed_public, options, tie_roles

# 投诉的事项、受理机构和保险类别互不替代。只补直接跟在投诉之后的事由。
_DAMAGE = re.compile(
    r"\s+(?:about|regarding|concerning|over|for)\s+"
    r"(?P<issue>(?:suspected |possible )?(?:smoke|ash|soot)(?: (?:or|and) (?:smoke|ash|soot))? damage"
    r"(?: (?:from|caused by|due to) (?:the )?(?:(?:Eaton|Palisades|Los Angeles|LA) )?(?:wild)?fires?)?)\b"
    r"(?=\s*(?:[.!?,]|$|(?:directly )?(?:to|with)\b))", re.I)
_AGENCY = re.compile(
    r"\s+(?:directly )?(?:to|with) (?:the )?(?P<name>(?:(?:Los Angeles|LA) County )?"
    r"(?:Department of )?Public Health)(?=\s*(?:[.!?,]|$|at\b|by\b|via\b))", re.I)


_DENIAL = re.compile(
    r"\b(?P<condition>who (?:believe|think|suspect) (?:that )?[^,;.!?]*?\b(?:denied|delayed)) "
    r"(?:(?:are|were) (?:encouraged|advised|urged) to|should|can|may)\s+$", re.I)
_PROVIDER = re.compile(r"\s+(?P<link>against|about|with|to) (?P<org>(?:an? |the |your )?insurance provider)\b", re.I)


def _complaint(p, s):
    out = dict(p)
    if m := _DENIAL.search(s, 0, p["start"]):
        out["scope_if"] = m.span("condition")
    if p.get("direction") != "do":
        return out
    issues = list(p.get("issues", []))
    source = p.get("recipient_span")
    if detail := _DAMAGE.match(s, p["end"]):
        # 旧词可能从损害名称的中部开始。补足同一事项，不能覆盖别的条件。
        issue = detail.span("issue")
        issues = sorted([pos for pos in issues if not _inside(pos, issue)] + [issue])
        out.update(context=issue, pending=False)
        if agency := _AGENCY.match(s, detail.end()):
            source = agency.span("name")
    elif provider := _PROVIDER.match(s, p["end"]):
        org = provider.span("org")
        issues = [pos for pos in issues if not _inside(pos, org)]
        if provider["link"].lower() in {"against", "about"}:
            out.update(against_span=org, context=issues[0] if issues else None)
        else:
            # 接收方本身不证明另有投诉事项。
            source = org
            out.update(context=issues[0] if issues else None, pending=not issues)
    if source:
        out.update(recipient="stated", recipient_span=source,
                   review_fields=[v for v in p.get("review_fields", []) if v != "recipient"])
    return dict(out, issues=issues)


# 限定主语和紧邻的权利、选择或命令。小额法庭中出现的名词不能单独充当申请动词。
_PRONOUN = r"(?P<who>they|you)"
_DECISION = r"(?:FEMA[’']s (?:determination|decision)|a FEMA (?:determination|decision))"
_LETTER = re.compile(
    r"^\s*(?:fact:\s*)?(?P<if>(?:if|when|every time) (?:(?P<first>an applicant receives)|you receive)"
    r" (?:a |the )?(?P<decision>(?:determination|decision) letter from FEMA)),\s+" + _PRONOUN
    + r" have (?:the |a )?right to (?P<v>appeal)\s*[.!]?\s*$", re.I)
_DISAGREE = re.compile(
    r"^\s*(?:fact:\s*)?(?P<if>if (?:(?P<first>(?:the|a|an) (?:survivor|applicant) disagrees)|you disagree)"
    r" with (?P<decision>" + _DECISION + r")),\s+" + _PRONOUN + r" can (?:always )?(?P<v>appeal)\s*[.!]?\s*$", re.I)
_RIGHT = re.compile(
    r"^\s*(?:fact:\s*)?(?:(?:you|applicants) have|(?:every|each|an) applicant has) (?:the |a )?right to "
    r"(?P<v>appeal) (?P<if>if you (?:are dissatisfied|disagree) with )?(?P<decision>"
    + _DECISION + r")\s*[.!]?\s*$", re.I)
_EVIDENCE = re.compile(
    r"^\s*(?:please |you (?:can|must|should) )?(?P<v>submit|send|provide) (?:your |the )?"
    r"(?P<o>proof of (?:your )?insurance (?:status|coverage)) to (?P<agency>FEMA)\s*[.!]?\s*$", re.I)
_LANDLORD = re.compile(
    r"^\s*(?:(?P<scope>for homes that were (?:either )?(?:completely|severely) (?:destroyed|damaged)"
    r"(?: or (?:severely|completely) (?:destroyed|damaged))?),\s*)?"
    r"(?:(?P<if>if your landlord (?:does not|doesn[’']t|fails to) return (?:your |the )?"
    r"(?:rent(?: and/or | and | or ))?(?:security )?deposit)(?:, or (?P<other>if you disagree with the amounts deducted))?,\s*)?"
    r"(?:you|tenants|renters) (?:can|may) (?P<v>sue) (?P<o>(?:(?P<party>your landlord|the landlord) )?"
    r"in small[- ]claims court)\b", re.I)
_REPORT = re.compile(
    r"^\s*(?P<if>if you (?:suspect|experience|encounter|witness) (?:rental )?price gouging),\s*"
    r"(?:please |you (?:can|may) )?(?P<v>file|submit|make) (?:a |your )?(?P<o>report)\b"
    r"(?: (?P<online>online))?(?: (?P<or>or) (?P<contact>contact|call) "
    r"(?P<who>(?:DCBA|the department)(?:[’']s)? consumer protection (?:team|unit))\b)?", re.I)
_LEASE = re.compile(
    r"^\s*(?:you|tenants|renters) have the (?:choice|option) to (?P<v>end|terminate) "
    r"(?P<o>(?:your|their) lease) (?P<or>or) (?P<back>return to) (?P<home>(?:your|their) home)"
    r"(?: (?P<condition>after (?:rental )?repairs are (?:made|completed)))?\s*[.!]?\s*$", re.I)


def _act(m, key, core=None, v="v", obj="o", *, limits=(), direction="do"):
    verb = m.span(v)
    thing = m.span(obj) if obj else None
    return dict(operation=key, core=core, verb=verb, obj=thing, direction=direction,
                start=verb[0], end=(thing or verb)[1], cue=m.span(),
                restrictions=[m.span(k) for k in limits if m[k]])


def _choices(s):
    if m := _LANDLORD.match(s):
        if m["if"] or m["party"]:
            yield _act(m, "sue_landlord", limits=("scope", "if", "other"))
    if m := _REPORT.match(s):
        report = _act(m, "report_gouging", limits=("if",))
        if m["online"]:
            report["route_target"] = m.span("online")
        if m["contact"]:
            report["connector"] = m.span("or")
            other = _act(m, "contact_consumer_office", v="contact", obj="who", limits=("if",))
            yield dict(other, connector=m.span("or"))
        yield report
    if m := _LEASE.fullmatch(s):
        yield dict(_act(m, "end_lease"), connector=m.span("or"))
        back = _act(m, "return_to_rental", v="back", obj="home", limits=("condition",))
        yield dict(back, connector=m.span("or"))
    if m := _LETTER.fullmatch(s) or _DISAGREE.fullmatch(s):
        mismatch = bool(m["first"]) != (m["who"].lower() == "they")
        p = _act(m, "appeal_fema", "K-R06-03", obj=None, limits=("if",))
        yield dict(p, context=m.span("decision"), risk=mismatch)
    if m := _RIGHT.fullmatch(s):
        p = _act(m, "appeal_fema", "K-R06-03", obj=None if m["if"] else "decision")
        if m["if"]:
            p.update(restrictions=[(m.start("if"), m.end("decision"))], context=m.span("decision"))
        yield p
    if m := _EVIDENCE.fullmatch(s):
        yield dict(_act(m, "submit_insurance_proof", "K-R06-02"), recipient_span=m.span("agency"),
                   recipient="stated")


# 公众邀请以行动本身和目标为准。报名、实际到岗和事后动员不能互换。
_REGISTER = re.compile(
    part._START + r"(?P<v>register|sign up) (?:to be|as) (?:a |an )?"
    r"(?P<o>(?:disaster |wildfire |fire )?(?:recovery|relief) volunteer)\s*[.!:]?\s*$", re.I)
_STOP = re.compile(
    r"^\s*while [^,;.!?]+\b(?:grateful|thankful) for your support,\s*please "
    r"(?P<neg>do not|don[’']t|never) (?P<v>drop off|bring|send) (?P<o>donations|supplies|goods|items) "
    r"(?P<site>(?:at|to) (?:the |local )?(?:fire stations?|shelters?)(?: or (?:fire stations?|shelters?))?)\b", re.I)
_FUND = re.compile(
    r"^\s*(?:for those who would like to help,\s*)?(?:you can (?:help|support (?:the |ongoing )?"
    r"recovery of (?:residents|survivors|families)) by |(?:please )?consider )"
    r"(?P<v>donating) to (?:our |the |a )?(?P<o>(?:wildfire|fire|disaster) (?:relief|response|recovery) fund)\b", re.I)
_VOICE = re.compile(
    part._START + r"(?:take a moment to )?(?:(?P<lead>share your (?:thoughts|feedback)) by )?"
    r"(?P<v>complet(?:e|ing)|fill(?:ing)? out) (?:our |the |this )?(?:online )?(?:\d{4} )?"
    r"(?P<o>(?:(?-i:[A-Z][\w’'-]*) )?(?:community|recovery|rebuilding) (?:priorities|planning|recovery) survey)\b", re.I)
_SURVEY_END = re.compile(
    r"(?:(?:by|before) (?:January|February|March|April|May|June|July|August|September|October|November|December)"
    r" \d{1,2}(?:st|nd|rd|th)?(?:,? \d{4})?)?[.!]?", re.I)
_DIRECT = re.compile(part._INVITE + part._NEG + r"$", re.I)
_REVOKED = re.compile(r"\b(?:withdrawn|revoked|retracted|suspended|cancelled|canceled|superseded)\b", re.I)
_CONSIDER = re.compile(
    part._START + r"consider (?P<v>volunteering|donating)(?: (?P<join>or|and) "
    r"(?P<second>donating|volunteering))?\s*[.!]?\s*$", re.I)
_GIFT = re.compile(part._START + r"(?P<v>make) a (?P<o>gift) (?:today|now)\s*[:.!]?\s*$", re.I)
_COLLECT = re.compile(
    r"^\s*(?P<o>donations) (?P<v>will be accepted)(?: locally)? at\b", re.I)


def _public(s):
    if m := _REGISTER.fullmatch(s):
        yield _act(m, "register_volunteer", part.SERVE)
    if m := _STOP.match(s):
        yield dict(_act(m, "donate", part.GIVE, direction="avoid"), route_target=m.span("site"))
    if m := _FUND.match(s):
        yield _act(m, "donate", part.GIVE)
    if (m := _VOICE.match(s)) and not part.NONCIVIC.search(s):
        # 前导反馈与后面的填表是同一要求。动名词单独出现不推出邀请。
        form = m["v"].lower()
        if bool(m["lead"]) == (form in ("completing", "filling out")):
            p = _act(m, "participate", part.VOICE)
            if m["lead"]:
                p["lead_verb"] = m.span("lead")
            tail = s[m.end():].strip()
            clear = m["lead"] or re.search(r"\b(?:please|take a moment to)\s+$", s[:m.start("v")], re.I)
            if not _SURVEY_END.fullmatch(tail) or not (clear or re.match(r"(?:by|before)\b", tail, re.I)):
                p.update(pending=True, review_fields=["survey_scope"])
            yield p
    # 意向或一般募款可能只关乎机构常规工作。未核实这次救灾用途时不算公众肯定。
    if m := _CONSIDER.fullmatch(s):
        for key in ("v", "second"):
            if m[key]:
                giving = m[key].lower() == "donating"
                p = _act(m, "donate" if giving else "volunteer", part.GIVE if giving else part.SERVE, key, None)
                if m["join"] and m["join"].lower() == "or":
                    p["connector"] = m.span("join")
                yield dict(p, pending=True, review_fields=["participation_purpose"])
    if m := _GIFT.fullmatch(s):
        yield dict(_act(m, "donate", part.GIVE), pending=True, review_fields=["donation_purpose"])
    if m := _COLLECT.match(s):
        yield dict(operation="donate", core=part.GIVE, direction="do", start=m.start("o"), end=m.end("o"),
                   verb=None, obj=m.span("o"), cue=m.span(), acceptance=m.span("v"),
                   pending=True, review_fields=["collection_scope"])


def _prepare(s, items):
    extra = list(_public(s))
    voice = next((p for p in extra if p["core"] == part.VOICE), None)
    for role, p in items:
        if p["operation"] == "complaint":
            p = _complaint(p, s)
        if role == "P":
            interval = p["start"], p["end"]
            if (p.get("nominal") and p["cue"][1] == p["end"] and s[slice(*interval)].lower() == "volunteer"
                    and _DIRECT.search(s[:p["start"]])):
                p = dict(p, nominal=False, verb=interval, obj=None)
            if voice and p["core"] == part.VOICE and interval in (voice.get("lead_verb"), (voice["start"], voice["end"])):
                if p["direction"] != voice["direction"]:
                    voice.update(risk=True, direction="pending")
                for k in ("risk", "pending", "audience_pending"):
                    if p.get(k):
                        voice[k] = True
                continue
        yield role, p
    for p in extra:
        if part._REVIEW.search(s) or part._PAST.search(s) or _REVOKED.search(s):
            p["risk"] = True
        yield "P", p
    for p in _choices(s):
        if _REVOKED.search(s):
            p["risk"] = True
        yield "A", p


def candidates(s):
    return evidence.candidates(s, prepare=_prepare)


# 只在有名词短语证据时复核旧动词。普通倒装、前置受事和名词化的申请不在此自动否决。
_NOUN = re.compile(
    r"\b(?:small[- ](?P<court>claims)\s+court|(?:file|make|submit|send|lodge)\s+"
    r"(?:an? |your |the |their )?(?:formal |insurance |written |police )?"
    r"(?P<head>reports?|complaints?|claims?|appeals?))\b", re.I)


def _inside(point, bounds):
    return bool(point and bounds and bounds[0] <= point[0] < point[1] <= bounds[1])


def _nouns(sentence, offset, rows):
    spans = [g._span(offset, m.span(m.lastgroup)) for m in _NOUN.finditer(sentence)]
    for row in rows:
        if (row["rule"] not in {"A.link", "A.general"} or not row.get("verb")
                or not any(_inside(row["verb"], v) for v in spans)):
            continue
        # 只在正确的任务已经明确且该名词在其对象内时，才消除多余提名。
        explained = not row.get("support") and not row.get("risks") and any(
            q["kind"] == "A" and q.get("operation") and q["direction"] == row["direction"]
            and _inside(row["verb"], q.get("obj")) for q in rows)
        if explained:
            revision._exclude(row, "embedded_noun")
        else:
            g._hold(row, "nominal_link", {"A"})
            row["review_fields"] = sorted(set(row.get("review_fields", [])) | {"action_link"})
            row["review_basis"] = "machine_form"
        row.update(core=None, patterns=[], frame="", obj=None, verb=None)


def review(text, sentence, offset, rows):
    grounding.review(text, sentence, offset, rows)
    _nouns(sentence, offset, rows)
    for row in rows:
        if row.get("operation") == "end_lease" and _LEASE.fullmatch(sentence):
            # 后项的修复条件只修饰回迁。保留整句供人工查阅。
            row["condition_cues"] = []
