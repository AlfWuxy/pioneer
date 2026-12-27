"""对 R11 已选的 S 复核入口。只返回类别、原因码和原文左闭右开位置。"""

import re


_KINDS = {"time", "place", "phone", "website", "email", "channel", "contact"}
_DUE = r"\b(?:deadline|cut[- ]?off(?: date)?|last (?:day|chance)|final (?:day|date)|closing date|due|expires?|ends?|closes?|no later than|extended (?:to|until|through))\b"
_OPEN = r"\b(?:hours?|open(?:s|ing)?|available|availability|starts?|starting|begins?|operates?|scheduled|appointments?|pickup|distribution|distributing|held|sessions?|walk.ins?|runs?|daily|weekdays?|weekends?)\b"
_CLOCK = r"\b\d{1,2}(?::\d\d)?\s*(?:a\.?m|p\.?m)\b|\b(?:noon|midnight)\b"
_STATE_PAST = r"\b(?:already (?:ended|passed|closed)|previously|yesterday|last (?:week|month|year)|(?:was|were|had been) (?:only |once )?(?:available|offered|provided|open|distributed|due|held)|(?:deadline|last day|cutoff) (?:was|passed|lapsed)|used to|ran out|rescinded|cancelled|canceled|expired|withdrawn)\b"
_STATE_UNCLEAR = r"\b(?:tentative|pending approval|subject to approval|not (?:yet )?(?:confirmed|approved|open|available|accepting)|(?:might|could|would|may soon) (?:be |become )?(?:open|available|offered|provide|offer)|plans? to|hopes? to|proposed|rumou?r|conflicting|unconfirmed)\b"
_OTHER = r"\b(?:different|unrelated|separate|another|instead|second (?:program|fund|service)|other (?:program|service|offer|benefit)|bids?|press briefing|budget vote|annual report)\b"
_SERVICES = r"\b(?:programs?|grants?|loans?|funds?|benefits?|vouchers?|clinics?|shelters?|services?|subsidies|subsidy)\b"
_PROVIDERS = r"\b(?:fema|sba|irs|calfresh|usps|edison|red cross|lafla|pasadena humane)\b"
_BACKREF = r"^(?:it|they|its|these|those|this|that|the (?:same |only )?(?:office|center|site|program|clinic|distribution|service|sessions?|masks?|supplies|offer|benefits?|grants?|deadline|cutoff|last day|closing date|access route|contact|portal)|hours|location|where|when|open|until|through|from|on|at)\b"


def _output(reasons, positions):
    ordered = sorted(positions, key=lambda p: (p[1], p[2], p[0]))
    return {
        "review": bool(reasons),
        "reasons": sorted(reasons),
        "access_kinds": sorted({k for k, _, _ in ordered}),
        "positions": [list(p) for p in ordered],
    }


def _span(value, length):
    if isinstance(value, (list, tuple)) and len(value) == 2:
        a, b = value
        if type(a) is int and type(b) is int and 0 <= a < b <= length:
            return a, b
    return None


def _times(raw, base):
    """逐个使用底层的报道日期排除条件，不能让整句的截止词支配所有时间。"""
    found = list(re.finditer(base.TIME, raw, re.I))
    previous = None
    for i, match in enumerate(found):
        left = found[i - 1].end() if i else 0
        right = found[i + 1].start() if i + 1 < len(found) else len(raw)
        view = raw[left:right]
        token = base.related_time(view)
        if not token:
            previous = None
            continue
        a = left + view.find(token)
        b = a + len(token)
        if a < left or b <= match.start() or a >= match.end():
            previous = None
            continue
        before = base.clean(raw[left:a])[-90:]
        after = base.clean(raw[b:right])[:60]
        stamp = base.clean(token)
        # 日期和紧邻的时刻可共同说明同一个期限。营业时段的终点不另造办理截止日。
        # 日期后另起的截止信息不反向支配该日期。反向关系只在明示系词或名词修饰时接受。
        due = re.search(_DUE, before) or re.match(r"^\s+(?:is |marks? |will be )(?:the )?" + _DUE, after)
        due = due or re.match(r"^\s+(?:application )?(?:deadline|cutoff)\b", after)
        scheduled = re.search(_OPEN, before) or re.match(r"^\s+(?:is |are )(?:the )?" + _OPEN, after)
        bound = re.match(r"^(?:by|until|through|before)\b", stamp)
        hours = re.search(_CLOCK, stamp) and (
            re.search(r"\b(?:hours?|open|operates?|from|between)\b", before)
            or (previous == "time" and not before.strip(". ,"))
        )
        joined = bool(previous and re.fullmatch(r"[.,\s]*(?:(?:at|on)\s+)?", before))
        combined = joined and bool(re.search(_CLOCK, stamp)) != bool(
            re.search(_CLOCK, base.clean(found[i - 1][0]))
        )
        if due or (bound and not hours):
            role = "deadline"
        elif joined and not bound and not re.match(r"^(?:from|after|between)\b", stamp):
            role = previous
        elif scheduled or hours or re.search(r"\b(?:daily|weekdays?|weekends?)\b", stamp):
            role = "time"
        elif previous == "time" and re.fullmatch(r"[.\s]*(?:to|and|until|[-–—])[.\s]*", before):
            role = "time"
        else:
            role = None
        if role:
            yield role, a, b, combined and previous == role
        previous = role


def _linked(main, extra, base):
    """仅在明确指回原项目时接受后句提供的入口或受益资格。"""
    if re.search(_OTHER, extra) or re.search(
        _SERVICES + r".{0,36}\b(?:and|or)\b.{0,36}" + _SERVICES, main
    ):
        return False
    a, b = (set(re.findall(_PROVIDERS, part)) for part in (main, extra))
    if a and b and a.isdisjoint(b):
        return False
    if base.same_named_program(main, extra):
        return True
    if re.search(r"\b(?:deadline|cutoff|closing date|last day) for\b", extra):
        return bool(re.search(r"\bfor (?:this|that|the same)\b", extra))
    return bool(re.match(_BACKREF, extra))


def audit_entry(m, text, engine):
    """只复核现有 S，不改动 m，不在其余正文寻找补证，不用系统日期推定时效。"""
    reasons, positions = set(), set()
    base = engine.base
    main = _span(m.get("clause_span"), len(text))
    if m.get("kind") != "S" or not main:
        return _output({"bad_candidate"}, positions)
    regions = {main: text[slice(*main)]}
    if regions[main] != m.get("quote"):
        return _output({"clause_mismatch"}, positions)
    for item in m.get("support") or ():
        span = _span(item, len(text))
        if not span or (span[0] < main[1] and main[0] < span[1]):
            reasons.add("bad_support")
            continue
        regions[span] = text[slice(*span)]
    if m.get("cross_sentence") and len(regions) == 1:
        reasons.add("missing_support")
    clean = {span: base.clean(value).strip() for span, value in regions.items()}
    head = clean[main]
    audience = engine.ROLE + "|" + base.AUD
    used, dated = {main}, {main}
    if not re.search(audience, head):
        # 上文受众须是清单导语、同句前置受益人，或由本句明确指回。
        owners = []
        for span, extra in clean.items():
            if span == main or not re.search(audience, extra):
                continue
            if span[0] >= main[1]:
                linked = _linked(head, extra, base)
            else:
                linked = (
                    extra.endswith(":")
                    or bool(re.match(r"^(?:resources?|offers?|help|services?|assistance) for\b", extra))
                    or (
                        re.match(r"^(?:for|to|among)\b", extra)
                        and text[span[1] : main[0]].strip() == ","
                    )
                    or bool(re.match(r"^(?:those|these|such|the same)\b", head))
                )
            if linked:
                owners.append(span)
        if len(owners) != 1:
            reasons.add("audience_link")
        used.update(owners)

    # 分句与支持句分别取证。拼接后才匹配到的入口不能当成一个原文位置。
    reported = m.get("access") or {}
    if not isinstance(reported, dict):
        return _output(reasons | {"bad_entry"}, positions)
    detected = {s: base.access(value) for s, value in regions.items()}
    expected_time = None
    for kind, value in reported.items():
        if kind not in _KINDS or not isinstance(value, str) or not value.strip():
            reasons.add("bad_entry")
            continue
        matches = []
        for span, raw in regions.items():
            if detected[span].get(kind) != value:
                continue
            for hit in re.finditer(r"(?<!\w)" + re.escape(value) + r"(?!\w)", raw):
                matches.append((span, span[0] + hit.start(), span[0] + hit.end()))
            if span == main and matches:
                break
        if len(matches) != 1:
            reasons.add("entry_ambiguous" if matches else "entry_unlocated")
            continue
        span, start, end = matches[0]
        used.add(span)
        dated.add(span)
        if span != main:
            gap = text[main[1] : span[0]]
            if (
                span[0] < main[1]
                or gap.strip()
                or gap.count("\n") > 1
                or not _linked(head, clean[span], base)
            ):
                reasons.add("entry_link")
        if kind == "time":
            expected_time = start, end
        else:
            positions.add((kind, start, end))

    # 只分析主分句与实际提供入口的支持句，受众导语中的日期不补作开放时间。
    deadlines = set()
    for span in sorted(dated):
        for kind, a, b, joined in _times(regions[span], base):
            start, end = a + span[0], b + span[0]
            if any(start < y and x < end for k, x, y in positions if k not in {"time", "deadline"}):
                continue
            positions.add((kind, start, end))
            if kind == "deadline" and not joined:
                deadlines.add((start, end))
    if len(deadlines) > 1:
        reasons.add("multiple_deadlines")
    if expected_time and not any(
        (x, y) == expected_time and k in {"time", "deadline"} for k, x, y in positions
    ):
        reasons.add("time_link")
    if m.get("deadline"):
        # 若旧版把首个开放日误标截止日，但后面有唯一独立截止日，保留两种实际位置。
        located = any(text[x:y] == m["deadline"] for k, x, y in positions if k in {"time", "deadline"})
        if not located or not any(k == "deadline" for k, _, _ in positions):
            reasons.add("deadline_link")
    if not reported or not positions:
        reasons.add("missing_entry")

    # 日期的有效性以报道时的措辞为准。明确有效的单个截止日无需另配动词、网址或地址。
    for span in used:
        raw = clean[span]
        if (
            engine.CUES["expired"].search(raw)
            or engine.CUES["past"].search(raw)
            or re.search(base.CLOSED, raw)
            or re.search(_STATE_PAST, raw)
        ):
            reasons.add("state_past")
        if (
            engine.CUES["uncertain"].search(raw)
            or re.search(base.PROPOSE, raw)
            or re.search(_STATE_UNCLEAR, raw)
        ):
            reasons.add("state_uncertain")
        if re.search(base.OTHER, raw) or engine.CUES["offtopic"].search(raw):
            reasons.add("scope_conflict")
    return _output(reasons, positions)
