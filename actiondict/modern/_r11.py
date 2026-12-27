"""R11 角色与对象判断。按调用选择补充规则，避免在版本之间修改全局开关。"""

from collections import defaultdict
from functools import lru_cache
from pathlib import Path
import json
import re

from . import _r10 as base


def require(value, message):
    if not value:
        raise ValueError(message)


def h(p, s):
    return bool(re.search(p, s, re.I))


ROLE = r"\b(?:people|residents?|evacuees?|families|survivors?|victims?|households?|parents?|workers?|renters?|tenants?|applicants?|homeowners?|property owners?|home owners?|owners?|customers?|claimants?|individuals?|policyholders?|consumers?|anyone|you|those (?:affected|displaced|who|in)|the public|drivers?|students?|children|commuters?)\b"
MOD = r"(?:should(?:n.t)?|shall|can|may|must|need(?:s)? to|have to|has to|will need to|ought to|are (?:now |still )?(?:able|eligible|allowed|required|encouraged|told|advised|instructed|urged|asked|invited|expected) to)"
ADVICE = r"\b(?:recommend\w*|advis\w*|told|tell\w*|remind\w*|instruct\w*|urg(?:e|ed|es|ing)|encourag\w*|warn\w*|ask\w*|order\w*|requir\w*|request\w*)\b"
ACTION = r"(?:apply|file|sign up|register|ask|call|visit|scan|submit|contact|email|dial|text|check|wear|avoid|leave|keep|evacuate|return|bring|use|take|test|request|download|complete|report|notify|pick up|collect|stay|document|review|obtain|look|send|replace|make|appeal|follow|monitor|seek|consult|schedule|clean|remove|hire|opt|create|enroll|verify|pay|protect|find|show|read|fill|close|shelter|move|discard|wash|update|set|prepare|turn|enter|do not|don.t|never|refrain|be prepared|be ready|install|reach out)"
ADMIN = r"\b(?:applications?|requests?|forms?|registration|enrollment|filings?|appeals?|deadline|last day|cutoff|last chance|final day|final date)\b"
ENTRY = r"(?:https?://|www\.|[a-z][a-z.-]+\.(?:com|gov|net|org|edu)\b|(?:\(?\d{3}\)?[ .-])\d{3}[ .-]\d{4}|\b(?:online|hotline|in person|send an email|by phone|by mail|by email)\b)"
INSTIT = r"\b(?:firefighters?|police|crews?|officials?|agenc\w*|departments?|city|county|senators?|mayor|employers?|emergency workers?|legislature|insurers?|insurance companies|businesses|contractors?|state|school districts?|utilities|utility|landlords?|regulators?|governor|administration|government|fema|lawmakers?)\b"
DOMAIN = r"\b(?:shelter|rent|housing|mask\w*|pills?|testing|damage|debris|evacu\w*|alerts?|emergency|recovery|recover|insur\w*|claims?|reimburs\w*|aid|assistance|relief|loans?|fema|sba|property|burn\w*|hazard\w*|toxic|contamin\w*|fires?|wildfires?|health|safety|rebuild\w*|reconstruct\w*|ash|water|soil|grants?|smoke|return|violations?|cleanup|clean.up|disaster|tenants?|tax|grants?|permit\w*|displaced|benefits?|register|counsel\w*|material\w*|donat\w*|supplies|sandbags?)\b"
CUES = {
    "audience": ROLE,
    "named": ROLE
    + r"(?:\s+(?:who .{1,58}?|affected by .{1,35}?|now|also|still|in .{1,35}?|impacted by .{1,35}?))?\s+"
    + MOD
    + r"\b",
    "imperative": r'^[\s“"‘\-\d*.():•]*(?:(?:please|always|also|never|first|then|now|remember to|be sure to)\s+)*'
    + ACTION
    + r"\b",
    "quoted": r'(?:[“":]|,\s)\s*(?:please |instead |always |first |then )?' + ACTION + r"\b",
    "request": ADVICE
    + r"\s+(?:all |that |affected |displaced |local |the |impacted |eligible |every |remaining ){0,3}"
    + ROLE
    + r".{0,85}?\b(?:to|should|must|can|avoid|stay|not)\b",
    "institution": INSTIT
    + r"\s+(?:also |now |still |themselves )?"
    + MOD
    + r"\b|"
    + ADVICE
    + r"\s+(?:that )?(?:the )?(?:[a-z-]+ ){0,3}"
    + INSTIT
    + r"\s+(?:to|must|should|need to)\b",
    "passive": r"\b(?:should|must|can|may|will need to)\s+(?:not )?be\s+(?:filed|submitted|used|worn|avoided|obtained|picked up|requested|replaced|left|closed|cleaned|tested|stored|kept|removed|completed|provided|sent|shown|made|delivered|reported|installed|filled out)\b",
    "route": ENTRY,
    "domain": DOMAIN,
    "advice": r"\b(?:advis\w*|warn\w*|recommend\w*|urg(?:e|ed|es|ing)|encourag\w*|suggest\w*)\b",
    "generic": r"\b(?:should|must|need to|are required to|are urged to|are advised to|advised to)\b",
    "uncertain": r"\b(?:unclear|unconfirmed|uncertain|dispute[sd]? whether|unknown|confusion (?:over|about)|remain\w* to be seen|nobody knows|unsure|not (?:yet )?clear|not say whether|not said whether|no word on|not (?:yet )?known|uncertainty|question (?:of |about )?whether|whether (?:or not )?"
    + ROLE
    + r" (?:can|could|may|should))\b",
    "past": r"\b(?:used to|last (?:year|month|week)|had to|should have|could have|would have|should.ve|would.ve|never got|had already|had been|had applied|has now ended|were (?:told|ordered|able|forced) to|in the days (?:following|after)|when the fire (?:broke out|started))\b",
    "current": r"\b(?:now|still|by (?:the )?deadline|remains? open|until further notice|currently|remains? available|ongoing|continue to|through (?:the )?(?:end|monday|tuesday|wednesday|thursday|friday|saturday|sunday))\b",
    "narrative": r"\b(?:he|she|i|we|my|us|her husband|his wife|their family|the family|they|they.re|we.re|he.s|she.s)\b",
    "expired": r"\b(?:den(?:y|ied|ies) (?:reports? )?that|false (?:that|claim)|no longer (?:open|eligible|available|can|need)|cannot (?:apply|file|access)|can.t (?:apply|file)|not allowed to|can no longer|(?:has|had|have) (?:already |now |since )?(?:expired|closed|ended|passed)|(?:does|do) not (?:need|have) to|need not)\b",
    "offtopic": r"\b(?:sign up for (?:our|the) (?:free |daily |morning |breaking )?(?:newsletter|digest|briefing|email)|subscribe to|reporting from|requests? for comment|email for comment|asked about|newsroom|obituar\w*|photo credit|follow (?:him|her|us|me)|advertis\w*|our journalism|subscribe now|newsletter|latest headlines|privacy policy|related stor\w*|submit (?:a |your )?(?:tip|letter)|send us|looking for (?:sources|stories)|sporting event|box office|coupon code|fundraising (?:target|goal))\b",
}
CUES = {k: re.compile(v, re.I) for k, v in CUES.items()}


def attrs(s, lx):
    t = base.clean(s).strip()
    z = {k for k, p in CUES.items() if p.search(t)}
    if h(ADMIN, t) and h(
        r"\b(?:deadline|due|closes?|by (?:the end|[a-z]{3,9} \d+)|now open|open until|last day|must be|are (?:being )?accepted|will be accepted|last chance|sign.up period|to (?:apply|register|enroll|submit|file)|must (?:submit|complete|register))\b",
        t,
    ):
        z.add("nominal")
    if h(base.OTHER, t) and not h(base.LOCAL, t):
        z.add("other")
    return z


def classify(m, t, lx):
    q = m["quote"]
    s = base.clean(q)
    z = attrs(q, lx)
    kind = m["kind"]
    if kind in ["X", "P", "R0"]:
        return kind, "keep." + kind, z
    if z & {"offtopic", "other"}:
        return "X", "R.topic", z
    if "uncertain" in z or h(
        r"\b(?:not (?:state|say|disclose|indicate|specify|know)|didn.t say) (?:if|whether|how|when)\b", s
    ):
        return (
            ("U", "R.unclear", z)
            if m["core_id"] != "OTHER" or ("domain" in z and "audience" in z)
            else ("X", "R.unclear_other", z)
        )
    if "expired" in z:
        return ("U", "R.conflict", z) if "current" in z else ("X", "R.denial", z)
    if h(
        r"\b(?:not to|against|should not|must not|do not|don.t|never|refrain from)\b.{0,30}\b(?:file|apply|use|visit|enter|sign|accept|return|go|pay|hire|drink|submit|contact|call|clean|wash|eat|pick up|bring|touch|drive|handle|send|move|test|give)\b",
        s,
    ) and not h(r"\b(?:forget|wait|delay|fail|hesitate|neglect|put off|skip)\b", s):
        if m["direction"] != "avoid":
            m["direction"] = "avoid"
            z.add("negative_scope")
            if h(r"\b(?:but|although|however|instead|rather than|because)\b", s):
                return "U", "R.mixed_direction", z
    has_actor = bool(z & {"named", "imperative", "request"})
    direct = has_actor or "quoted" in z
    if kind == "S":
        if h(
            r"\b(?:sent|provided|distributed|offered|handed out|received|gave out|delivered|were given|opened last|spent|allocated|approved|funded|committed|raised|awarded|issued|announced on)\b",
            s,
        ) and not h(
            r"\b(?:will (?:still )?be|through|available (?:to|for|on|until|through)|can (?:now|still)|remain\w* (?:open|available)|deadline|ends?|last day)\b",
            s,
        ):
            return "X", "S.past_distribution", z
        support = " ".join(t[a:b] for a, b in m["support"])
        audience = h(ROLE + "|" + base.AUD, s + " " + support)
        if not audience or not m["access"]:
            return "R0", "S.partial", z
        if h(
            r"\b(?:eligibility (?:determinations?|rules)|proposal|tentative|campaign|fundraising|plans? to|intends? to|hopes? to|could (?:offer|provide)|may soon|proposed|would (?:open|provide|offer)|set a goal|was expected to)\b",
            s,
        ):
            return "U", "S.state", z
        if h(
            r"\b(?:was|were|had|used to be|announced|approved|opened|voted|declared|met|reported|launched)\b",
            s,
        ) and not h(
            r"\b(?:until|through|ends?|last day|deadline|now|still|can|available|will|open to|closes?|extended)\b",
            s,
        ):
            return "U", "S.event_time", z
        if (
            "time" in m["access"]
            and len(m["access"]) == 1
            and not m["deadline"]
            and not h(
                r"\b(?:on|from|opening|opens|hours|between|appointment|begins|available|distribution|starting|starting on|daily|starts|operates)\b",
                s,
            )
        ):
            return "U", "S.time_link", z
        if (
            "narrative" in z
            and not (has_actor or "current" in z or "route" in z)
            and h(
                r"\b(?:said (?:he|she|they)|my|i|me|her (?:home|case|family)|his (?:home|case|family))\b",
                s,
            )
        ):
            return "U", "S.personal", z
        return "S", "S.deadline" if m["deadline"] and set(m["access"]) == {"time"} else "S.entry", z
    if "institution" in z and not has_actor:
        return "X", "R.nonresident", z
    if "past" in z and "current" not in z and not ("imperative" in z or "named" in z):
        return (
            ("U", "R.time_check", z)
            if "request" in z
            and not h(r"\b(?:had to|were ordered to|should have|used to|when the fire)\b", s)
            else ("X", "R.history", z)
        )
    if h(r"\b(?:should(?:.ve| have)|could have|would have|might have)\b", s) and not has_actor:
        return "X", "R.counterfactual", z
    if h(
        r"\b(?:asked|told|demanded|urged|requested|pressed|ordered|wanted|called on|expected)\s+(?:that )?(?:their |the |his |her |my |our |a |local ){0,2}(?:insurance companies|insurers?|utility|counties|city|agency|government|officials?|governor|mayor|police|crews?|firefighters?|landlord|department|fema)\b",
        s,
    ) and not ("named" in z and h(r"\b(?:request|ask|contact|call)\b", s)):
        return "X", "R.wrong_target", z
    if (
        "narrative" in z
        and not has_actor
        and not z & {"audience", "route", "passive"}
        and h(
            r"\b(?:i|we|he|she|they|his|her|my|our)\b.{0,45}\b(?:had|have|could|should|may|might|would|need|can|must|wanted|hopes?|plans?|decided|told|asked|said|tried|filed|submitted|applied|left|went)\b",
            s,
        )
    ):
        return (
            ("U", "R.reported_advice", z)
            if "advice" in z and "domain" in z
            else ("X", "R.personal_history", z)
        )
    if m["frame"] and lx.frames_by_id[m["frame"]].get("use") == "review":
        return "U", "R.source_scope", z
    if m["frame"] in ("F021", "F022", "F027") and m["direction"] != "avoid":
        return "U", "R.protection_direction", z
    if m["core_id"] == "K-R14-02" and h(
        r"\b(?:boarding|foster|veterinar\w*|pet food|animal shelter)\b", s
    ):
        return "U", "R.pet_service", z
    full = bool(m["verb_span"] and m["object_span"])
    anchors = bool(m["object_span"] or (m["cross_sentence"] and m["support"]))
    if kind == "A":
        # 语式与动宾分级取证，语境不足的线索不自动进入分子。
        if (
            "nominal" in z
            and "domain" in z
            and (
                "audience" in z
                or h(
                    r"\b(?:fema|sba|right.of.entry|insurance|assistance|application form|debris removal|individual aid|tax relief)\b",
                    s,
                )
            )
        ):
            return "A", "A.nominal", z
        if full and (
            direct
            or z & {"passive", "route"}
            or (
                "advice" in z
                and (
                    h(
                        r"\b(?:health|officials?|experts?|authorities|public|fire|residents?|consumers?|people)\b",
                        s,
                    )
                    or "audience" in z
                )
            )
        ):
            return "A", "A.link", z
        if full and "generic" in z and (not z & {"narrative", "institution"} or "audience" in z):
            return "A", "A.general", z
        if (
            anchors
            and (has_actor or ("advice" in z and "audience" in z) or ("route" in z and "domain" in z))
            and (
                h(r"\b" + ACTION + r"\b", s)
                or h(r"\b(?:to be|should be|are encouraged|are urged|recommended|urged)\b", s)
            )
        ):
            return "A", "A.context", z
        if (
            m["cross_sentence"]
            and m["support"]
            and ("imperative" in z or "named" in z)
            and h(r"\b" + ACTION + r"\b", s)
        ):
            return "A", "A.reference", z
        if not (full or has_actor or "domain" in z or "route" in z):
            return "X", "R.topic_only", z
        return "U", "R.weak_A", z
    if kind == "U":
        if m["rule"] not in {"U5", "U.lexical", "4c"}:
            return (
                ("U", "R.retained", z)
                if "domain" in z or m["core_id"] != "OTHER"
                else ("X", "R.no_object", z)
            )
        if (has_actor or "route" in z or "nominal" in z or "passive" in z or "advice" in z) and (
            "domain" in z or (full and m["core_id"] != "OTHER")
        ):
            return "U", "R.locate", z
        if full and ("audience" in z or "generic" in z) and "domain" in z:
            return "U", "R.role", z
        return "X", "R.unlinked", z
    return kind, "keep", z


@lru_cache(maxsize=1)
def load_more():
    rules = json.loads(Path(__file__).with_name("supplements.json").read_text(encoding="utf-8"))
    return tuple(
        (r["code"], r["core"], r["act"], r["object"], re.compile(r"\b" + r["regex"], re.I))
        for r in rules
    )


def supplements(m, text, lx, z, kind):
    if m["kind"] == "P" or kind == "S":
        return []
    q = m["quote"]
    s = base.clean(q)
    if z & {"offtopic", "other", "uncertain", "expired"} or (
        "institution" in z and not z & {"request", "named"}
    ):
        return []
    if not (h(base.FIRE, text) and h(base.LOCAL, text)):
        return []
    if m["rule"].startswith(("2e", "N1", "1f.", "4", "3c", "2a", "3d.")):
        return []
    if not z & {
        "named",
        "imperative",
        "request",
        "quoted",
        "advice",
        "route",
        "passive",
        "nominal",
        "generic",
    }:
        return []
    if "past" in z and "current" not in z:
        return []
    if h(
        r"\b(?:can.t|cannot|would have|was forced to|no need|no plans|previously|may not|is unable|was unable)\b",
        s,
    ):
        return []
    if "narrative" in z and not z & {"named", "imperative", "request"}:
        return []
    out = []
    for code, k, act, obj, pat in load_more():
        for match in pat.finditer(s):
            if code in ("D07", "D13") and not h(r"\bfema\b|federal emergency management agency", s):
                continue
            if code == "D02" and not h(
                r"\b(?:policyholders?|insur\w*|adjusters?|homeowners?|coverage|claims? representatives?)\b",
                s,
            ):
                continue
            if code == "D05" and not h(
                r"\b(?:evacuat\w*|warnings?|immediately|now|watch|debris flow|storm|wildfire\w*|danger|flood\w*|ordered|leave|safety|urged)\b",
                s,
            ):
                continue
            if code == "D08" and not h(
                r"\b(?:safe\w*|cleared|orders?|authorized|allowed|advis\w*|should|before|only|warned|conditions?|until|avoid|advised|permission|re.opened|reopened|officials|lifted|permitted)\b",
                s,
            ):
                continue
            if (
                code in ("D11", "D12")
                and match["v"] in ("get", "have", "check")
                and not h(
                    r"\b(?:tested|testing|check\w*|sampl\w*|inspect\w*|lead|contamin\w*)\b", match["o"]
                )
            ):
                continue
            if code == "D03":
                act = (
                    "sign"
                    if match["v"] == "sign"
                    else ("complete" if match["v"] in ("complete", "fill out") else "submit")
                )
            if code == "D14" and kind == "A" and m["core_id"] != "K-R12-02":
                continue
            lead = s[max(0, match.start() - 120) : match.start()]
            if h(
                r"\b(?:wanted to|hopes? to|used to|planned to|were forced to|refused to|were waiting to|able to finally|trying to|tried to|in order to|did not|has not|failed to|hard to|struggling to|unable to)\s*$",
                lead,
            ):
                continue
            if not (
                h(
                    r'(?:^|[.“":,])\s*(?:please |also |first |then |always |never |do not |don.t )?$',
                    lead,
                )
                or h(
                    r"\b(?:to|can|must|should|may|now|not|still|also|immediately|never|online|directly|can still|always|until|advised|again)\s*$",
                    lead,
                )
                or z & {"named", "request"}
            ):
                continue
            if h(
                r"\b(?:i|we|they|he|she|firm|city|officials?|insurance companies)\s+(?:also |now )?(?:can|should|must|will|may|need to|were able to)\s*$",
                lead,
            ):
                continue
            a = m["clause_span"][0]
            v1, v2 = match.span("v")
            o1, o2 = match.span("o")
            d = (
                "avoid"
                if h(r"\b(?:not|never|don.t|shouldn.t|mustn.t|avoid)\s+(?:ever |again )?$", lead)
                else "do"
            )
            if d == "avoid" and not k.startswith(("K-R01", "K-R02", "K-R03", "K-R05", "K-R13")):
                continue
            n = {**m, **base.details(q)}
            n.update(
                rule=code,
                reason="真实开发语料引出的动宾候选，须人工复核",
                frame="",
                pattern_ids=[],
                pattern_route=[],
                anchor=q[v1:o2],
                start=a + v1,
                end=a + o2,
                core_id=k,
                type=lx.core[k]["type"],
                direction=d,
                kind="A",
                status="Yes",
                actor="resident",
                act=act,
                object=obj,
                surface_act=q[v1:v2],
                surface_object=q[o1:o2],
                verb_span=[a + v1, a + v2],
                object_span=[a + o1, a + o2],
                address="group" if "audience" in z else "reader",
                strength=(
                    "must"
                    if h(r"\b(?:required|must|shall)\b", s)
                    else ("can" if h(r"\b(?:may|can)\b", s) else "should")
                ),
                cross_sentence=0,
                support=[],
                instance=base.extract(r"\b(?:FEMA|SBA|CalFresh|IRS|Red Cross|Edison)\b", q),
                indirect=0,
                condition=base.extract(
                    r"\b(?:if|when|unless|before|until|only after)\b[^,.!?]{1,128}", q
                ),
            )
            if code in ("D11", "D12"):
                n["act"] = "test"
            out.append(n)
    return out


def analyze(lx, text, *, include_supplements):
    mentions, trace = base.analyze(lx, text)
    ment = []
    by = defaultdict(list)
    for m in mentions:
        by[tuple(m["clause_span"])].append(m)
    for u in trace:
        oldrows = by[tuple(u["span"])]
        new = []
        extra = []
        for m0 in oldrows:
            m = m0.copy()
            prior = m["kind"]
            k, r, z = classify(m, text, lx)
            # 旧证据和新判读同时保存。按分句运行补充检查，不据文章级别选择句子。
            if include_supplements and not new:
                extra = supplements(m, text, lx, z, k)
            m.update(
                prior_kind=prior, prior_rule=m0["rule"], rule=r, kind=k, features=sorted(z), step_id=""
            )
            m["status"] = {
                "A": "Yes",
                "S": "Yes",
                "P": "Stored",
                "U": "Check",
                "R0": "Stored",
                "X": "No",
            }[k]
            if k != prior:
                m["reason"] = r
                if k == "X":
                    m["actor"] = "excluded"
                if k == "R0":
                    m["actor"] = "service_only"
            new.append(m)
        chosen = []
        for n in extra:
            mi = next(
                (
                    m
                    for m in new
                    if m["kind"] == "A"
                    and m["core_id"] == n["core_id"]
                    and max(m["start"], n["start"]) < min(m["end"], n["end"])
                ),
                None,
            )
            if mi:
                mi.setdefault("also", []).append(n["rule"])
                if not mi["verb_span"] or not mi["object_span"]:
                    for key in (
                        "surface_act",
                        "surface_object",
                        "verb_span",
                        "object_span",
                        "anchor",
                        "start",
                        "end",
                    ):
                        mi[key] = n[key]
                continue
            if any(
                m["kind"] == "A" and max(m["start"], n["start"]) < min(m["end"], n["end"])
                for m in new + chosen
            ):
                continue
            if any(m["kind"] == "S" and m["core_id"] == n["core_id"] for m in new):
                continue
            if len(new) == 1 and new[0]["kind"] in ("U", "X", "R0"):
                oldrow = new[0]
                n.update(
                    prior_kind=oldrow["prior_kind"],
                    prior_rule=oldrow["prior_rule"],
                    features=oldrow["features"],
                )
                new = [n]
            else:
                n.update(prior_kind="none", prior_rule="none", features=sorted(z))
                chosen.append(n)
        ment.extend(new + chosen)
    steps = {}
    for m in ment:
        for field, txt in [("verb_span", "surface_act"), ("object_span", "surface_object")]:
            if m[field]:
                require(text[slice(*m[field])] == m[txt], "动宾位置不符")
        require(text[m["start"] : m["end"]] == m["anchor"], "主锚点不符")
        require(text[slice(*m["clause_span"])] == m["quote"], "分句位置不符")
        if m["kind"] in ("A", "S", "P"):
            sig = tuple(
                m[a].casefold() for a in ("act", "object", "actor", "direction", "instance", "condition")
            )
            m["step_id"] = steps.setdefault(sig, "s%04d" % (len(steps) + 1))
        else:
            m["step_id"] = ""
        m["auto_context_end"] = max([m["clause_span"][1]] + [b for a, b in m["support"]])
        m["access_kind"] = "|".join(
            sorted({"deadline" if a == "time" and m["deadline"] else a for a in m["access"]})
        )
    return ment
