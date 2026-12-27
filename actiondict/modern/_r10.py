"""R10.4 的词法检索和语境判断。内部记录仅供同次分析，公开返回值由外层筛选。"""

from pathlib import Path
from collections import defaultdict
from functools import lru_cache
import json
import re

# 所有位置均为原正文的 Unicode 码点，左闭右开。仅在检索视图归一空格、标点与词形。
RXWORD = re.compile(r"[A-Za-z0-9]+(?:['’][A-Za-z]+)?")


def tok(s):
    return [(m[0].lower().replace("’", "'"), m.start(), m.end()) for m in RXWORD.finditer(s)]


def plain(s):
    return " ".join(w for w, _, _ in tok(s))


def has(p, s):
    return bool(re.search(p, s, re.I))


def extract(p, s):
    m = re.search(p, s, re.I)
    return m[0] if m else ""


def spanstrip(s, a, b):
    while a < b and s[a].isspace():
        a += 1
    while b > a and s[b - 1].isspace():
        b -= 1
    return a, b


def sentences(text):
    # 分隔正文内清单、小标题和完整句，保留缩写、金额、电话与链接。独立标题不拼接。
    start = 0
    for m in re.finditer(r'(?:[.!?]+[”"\u2019’)]*(?=\s|$)|\n+)', text):
        if m[0].startswith("."):
            prefix = text[max(0, m.start() - 18) : m.start()].lower()
            if has(
                r"\b(?:mr|mrs|ms|dr|jr|sr|st|ave|blvd|dept|no|prof|gen|gov|jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec|e\.g|i\.e|u\.s|l\.a)$",
                prefix,
            ):
                continue
            if has(r"\b[ap]\.m$", prefix) and not has(r"^\s+[A-Z]", text[m.end() : m.end() + 12]):
                continue
        if m[0].startswith(".") and re.fullmatch(r"\s*[QAqa]", text[start : m.start()]):
            continue
        a, b = spanstrip(text, start, m.end())
        if a < b:
            yield a, b
        start = m.end()
    a, b = spanstrip(text, start, len(text))
    if a < b:
        yield a, b


IRREG = {
    "go": "went gone goes",
    "get": "got gotten getting",
    "set": "setting",
    "put": "putting",
    "take": "took taken",
    "give": "gave given",
    "keep": "kept",
    "make": "made",
    "leave": "left",
    "find": "found",
    "tell": "told",
    "send": "sent",
    "bring": "brought",
    "seek": "sought",
    "wear": "wore worn",
    "do": "did done does doing",
    "have": "has had",
    "pay": "paid",
    "hold": "held",
    "speak": "spoke spoken",
    "sell": "sold",
    "buy": "bought",
    "fill": "filled",
    "drive": "drove driven",
    "read": "read",
    "cut": "cutting",
    "lose": "lost",
    "begin": "began begun beginning",
    "show": "shown",
    "sign": "signed",
    "be": "is are was were been",
    "run": "running ran",
    "hear": "heard",
    "build": "built",
    "rebuild": "rebuilt",
    "write": "wrote written",
    "meet": "met",
    "choose": "chose chosen",
    "check": "checked",
    "hang": "hung",
    "submit": "submitted submitting",
    "drop": "dropped dropping",
    "stop": "stopped stopping",
    "plan": "planned planning",
    "shop": "shopped shopping",
    "dig": "dug digging",
    "fly": "flew flown",
    "call": "called",
    "wet": "wetting",
    "shut": "shutting",
    "let": "letting",
}


@lru_cache(maxsize=16000)
def inflect(w, verb=True):
    if len(w) < 3 or not w.isalpha():
        return {w}
    forms = {w}
    if w.endswith("y") and len(w) > 1 and w[-2] not in "aeiou":
        forms.add(w[:-1] + "ies")
    elif w.endswith(("x", "s", "ch", "sh", "z")):
        forms.add(w + "es")
    else:
        forms.add(w + "s")
    if verb:
        if w.endswith("e"):
            forms.update([w + "d", w[:-1] + "ing"])
        elif w.endswith("y") and w[-2] not in "aeiou":
            forms.update([w[:-1] + "ied", w + "ing"])
        elif w not in IRREG:
            forms.update([w + "ed", w + "ing"])
        forms.update(IRREG.get(w, "").split())
        if w in IRREG and not any(x.endswith("ing") for x in forms):
            forms.add((w[:-1] if w.endswith("e") else w) + "ing")
    return forms


class Lexicon:
    def __init__(self):
        d = json.loads(Path(__file__).with_name("lexicon.json").read_text(encoding="utf-8"))
        self.core = {c["core_id"]: c for c in d["cores"]}
        self.guide = {
            k: re.compile(r"\b(?:" + c["object_cue"] + r")\b", re.I) for k, c in self.core.items()
        }
        self.rules = {}
        # 每种词组仅建一次索引。词条的状态与被检索的形式一起保存。
        index = defaultdict(lambda: defaultdict(list))
        for k, c in self.core.items():
            for p in c["patterns"]:
                pid = p["id"]
                self.rules[pid] = p
                for field, kind in [("verbs", "v"), ("nominals", "n"), ("anchors", "o")]:
                    for s in p[field]:
                        ws = tuple(plain(s).split())
                        if not ws:
                            continue
                        variants = [ws]
                        if kind == "v":
                            variants = [(v,) + ws[1:] for v in sorted(inflect(ws[0]))]
                        elif ws[-1].isalpha() and not ws[-1].endswith("s"):
                            variants = [ws[:-1] + (v,) for v in sorted(inflect(ws[-1], False))]
                        for phrase in variants:
                            index[phrase[0]][phrase].append((pid, kind, s))
                p["_co"] = [{plain(u) for u in group} for group in p["co_anchors"]]
                p["_not"] = {plain(u) for u in p["exclude"]}
        self.index = {k: dict(v) for k, v in index.items()}
        self.initials = {
            a
            for a, g in self.index.items()
            if any(
                a == src.split()[0].lower()
                for grp in g.values()
                for pid, kind, src in grp
                if kind == "v" and self.rules[pid]["route"] == "candidate"
            )
        }
        self.frames = []
        for k, c in self.core.items():
            for f in c.get("frames", []):
                forms = set()
                for phrase in f["expressions"]:
                    v, *rest = plain(phrase).split()
                    forms.update(" ".join([stem] + rest) for stem in inflect(v))
                vr = re.compile(
                    r"\b(?:"
                    + "|".join(re.escape(a) for a in sorted(forms, key=lambda x: (-len(x), x)))
                    + r")\b"
                )
                oc = re.compile(r"\b(?:" + f["target_regex"] + r")\b")
                self.frames.append((k, vr, oc, f))

    def event_matches(self, s):
        # 在归一化视图检索，返回原文位置。保留词形证据和规范标签，不能将两者当成同一字段。
        ts = tok(s)
        words = " ".join(q[0] for q in ts)
        index = {}
        i = 0
        for w, u, v in ts:
            index[i] = u
            index[i + len(w)] = v
            i += len(w) + 1
        rows = []
        for k, vr, oc, f in self.frames:
            if not vr.search(words):
                continue
            objects = list(oc.finditer(words))
            if not objects:
                continue
            if (
                k == "K-R05-03"
                and "contact details" in f["object"]
                and not has(r"\b(?:insurance|insurer\w*|adjuster)\b", words)
            ):
                continue
            if k == "K-R03-09" and not has(
                r"\b(?:spoiled|ash|soot|smoke|toxic|mold|scorched|heat|dirty|fire|damaged|contaminated|smell|odor|unsafe|power|outage|freezer)\b",
                words,
            ):
                continue
            if k == "K-R05-06" and not has(
                r"\b(?:insurance|insur\w*|ale|policyholders?|adjuster\w*|contents|coverage|inventory|living expenses?|claim\w*)\b",
                words,
            ):
                continue
            if k == "K-R01-01" and has(
                r"\bleave (?:the |your |those |their |a |dirty |wet |dusty |muddy )*(?:shoes?|boots?|clothing|ash|work clothes|clothes|keys?|lock|gate|belongings|items?|phone number|contact|message)\b",
                words,
            ):
                continue
            if (
                k == "K-R03-11"
                and f["act"] == "leave outside"
                and not has(
                    r"\b(?:outdoors|out of|at the door|porch|outside|before (?:you )?enter\w*|at the entrance|before returning|away from|off|dirty|contaminated|dusty|muddy|ash covered)\b",
                    words,
                )
            ):
                continue
            if (
                k == "K-R11-01"
                and f["act"] == "authorize"
                and not has(r"\b(?:meter\w*|electric\w*|utilities|utility|power|gas|water)\b", words)
            ):
                continue
            if (
                k == "K-R04-01"
                and f["act"] in ("review", "report")
                and not has(
                    r"\b(?:entry|consent|property|lot|debris|parcel|inspect\w*|boundary|rubble)\b", words
                )
            ):
                continue
            if k == "K-R06-02" and not has(r"\bfema\b", words):
                continue
            if (
                k == "K-R07-01"
                and f["act"] == "complete"
                and not (
                    has(r"\b(?:housing|temporary apartments?|lodging|shelter|accommodation)\b", words)
                    and has(
                        r"\b(?:match\w*|connect\w*|referral|place\w*|surveys?|forms?|questionnaires?)\b",
                        words,
                    )
                )
            ):
                continue
            if (
                k == "K-R13-02"
                and f["act"] == "pay"
                and not has(
                    r"\b(?:contractor|checks?|hiring|contract|service|builder|payment|hand over|deposit)\b",
                    words,
                )
            ):
                continue
            if k == "K-R03-10" and not has(r"\b(?:keep|prevent|away from|off|out of)\b", words):
                continue
            if k.startswith("K-PUB"):
                continue
            for v in vr.finditer(words):
                for o in objects:
                    if v.start() < o.end() and o.start() < v.end():
                        continue
                    if any(a not in index for a in (v.start(), v.end(), o.start(), o.end())):
                        continue
                    a, b = index[v.start()], index[v.end()]
                    x, y = index[o.start()], index[o.end()]
                    gap = max(a - y, x - b, 0)
                    # 优先选择在原句中有明确对象的短路径。倒装仍保留。
                    score = (
                        int(x < a),
                        int(gap > 80),
                        -len(o[0].split()),
                        gap,
                        -len(v[0]),
                        a,
                        f["frame_id"],
                    )
                    rows.append(
                        dict(
                            core=k,
                            frame_id=f["frame_id"],
                            verb_span=[a, b],
                            object_span=[x, y],
                            act=f["act"],
                            object=f["object"],
                            score=score,
                        )
                    )
        return sorted(rows, key=lambda x: x["score"])

    def match(self, s, limit=None):
        tokens = tok(s)
        words = tuple(t[0] for t in tokens)
        txt = " " + " ".join(words) + " "
        by = defaultdict(lambda: defaultdict(list))
        for i, w in enumerate(words):
            for ff, links in self.index.get(w, {}).items():
                j = i + len(ff)
                if words[i:j] != ff:
                    continue
                for pid, kind, src in links:
                    by[pid][kind].append((i, j, src))
        results = []
        soft = []
        for pid, parts in by.items():
            if "o" not in parts or not ("v" in parts or "n" in parts):
                continue
            p = self.rules[pid]
            blocked = next((u for u in sorted(p["_not"]) if " " + u + " " in txt), None)
            co = all(any(" " + u + " " in txt for u in group) for group in p["_co"])
            for kind in ("v", "n"):
                for i, j, v in parts.get(kind, []):
                    for a, b, o in parts["o"]:
                        if a == i and b == j and kind == "v":
                            continue
                        gap = max(a - j, i - b, 0)
                        reverse = a < i
                        reason = (
                            "exclude:" + blocked
                            if blocked
                            else (
                                "co_anchor"
                                if not co
                                else "distance" if limit is not None and gap > limit else ""
                            )
                        )
                        hit = dict(
                            pid=pid,
                            core=pid.split("/")[0],
                            route=p["route"],
                            verb=v,
                            object=o,
                            nominal=int(kind == "n"),
                            start=tokens[i][1],
                            end=tokens[j - 1][2],
                            obj_start=tokens[a][1],
                            obj_end=tokens[b - 1][2],
                            gap=gap,
                            reverse=int(reverse),
                            weak=int(p["weak_verb"]),
                            polarity=(
                                [p["verb_polarity"][v]]
                                if v in p.get("verb_polarity", {})
                                else p["polarity"]
                            ),
                            blocked=reason,
                        )
                        if reason:
                            soft.append(hit)
                        else:
                            results.append(hit)
        # 同核心、同动作起点、同对象起点的重叠短语不重复生成步骤，仍留所有模板编号。
        order = lambda h: (
            h["route"] != "candidate",
            h["route"] == "trace_only",
            h["gap"] > 10,
            h["reverse"],
            h["weak"],
            -(h["obj_end"] - h["obj_start"]),
            h["gap"],
            -len(h["verb"]),
            h["pid"],
        )
        return sorted(results, key=order), soft


# 以下是可逐条检查的语言线索，非官方词形证据。只做文本分流。
LOCAL = r"\b(?:eaton|palisades|altadena|malibu|pasadena|pacific palisades|l\.?a\.? (?:county )?(?:fires?|wildfires?)|los angeles (?:county )?(?:fires?|wildfires?)|january (?:7 |2025 )?(?:fires?|wildfires?))\b"
FIRE = r"\b(?:wildfires?|fires?|burn(?:ed|t)? (?:scar|area|zone|lot|property|house|home|site|out)|ash(?:es)?|soot|burned down|firestorm|fire[- ]damaged|fire[- ]affected|fire[- ]related|fire debris)\b"
OTHER = r"\b(?:hurricanes?|(?:hit|displaced|affected) by (?:the |a )(?:earlier |separate |other |last year.s )?(?:flood|hurricane|cyclone|landslide)|tornado(?:es)?|earthquakes?|north carolina|florida|texas floods?|hughes fire|camp fire|paradise fire|dixie fire|maui|marshall fire|ventura fires?|canadian wildfire\w*|other disasters?|other fires?)\b"
FUTURE = r"\b(?:next (?:wildfire|fire) season|before fire season|future (?:wild)?fire seasons?|statewide preparations?|future (?:wild)?fires? (?:in general|statewide)|every californian|yearly preparedness)\b"
AUD = r"\b(?:survivors?|evacuees?|displaced|(?:fire|wildfire) (?:victims?|families|households?|residents?)|(?:altadena|palisades|eaton|malibu|pasadena|affected|burned.out|displaced|impacted) (?:area )?(?:people|families|households?|residents?|homeowners?|renters?|tenants?|owners?|parents?|students?)|(?:who|that|whose|those) (?:have |were |are )?(?:lost|affected|displaced|evacuated|impacted|homes? (?:burned|were|was)|property burned)|in (?:a |the )?(?:burn|evacuation|fire) (?:zone|area)|people (?:affected|displaced)|families (?:impacted|affected)|anyone (?:affected|displaced))\b"
PEOPLE = r"\b(?:you|your|locals?|people|anyone|individuals?|residents?|families|family|tenants?|renters?|homeowners?|home owners?|property owners?|owners?|households?|students?|workers?|parents?|survivors?|evacuees?|victims?|applicants?|borrowers?|policyholders?|occupants?|neighbors?|drivers?|swimmers?|pet owners?|children|patients?|customers?|adults?)\b"
AGENCIES = r"\b(?:the (?:county|agency|state|city|district|government|company|council)|firefighters?|officers?|officials?|inspectors?|deputies|first responders?|fema|epa|the red cross|the corps|(?:army )?corps of engineers|[a-z]+ crews?|landlords?|contractors?|employers?|companies|business(?:es)?|shop owners?|store owners?|restaurant owners?|business owners?|public agencies|school administrators?|schools?|property managers?|park (?:managers?|operators?|staff|rangers?)|insurers?|emergency managers?|utilities|cities|personnel|shelter staff|firms?|hotels?)\b"
AUX = r"(?:can(?:not|'t)?|could|must(?:n't)?|may|should(?:n't)?|shall|ought to|have to|need to|will need to|will be able to|have \d+ days to|(?:is|are) (?:now |still )?(?:able|eligible|allowed|required|encouraged|advised|asked|invited|urged|welcome|free|entitled) to)"
RECOMMEND = r"\b(?:advise[sd]?|recommends?|suggests?|encourages?|urges?|asks?|tell[s]?|warns?|calls? on|reminds?|instructs?|orders?|told|urged|encouraged|warned|asked|invited|advised|instructed|ordered)\b"
SIGNAL = (
    r"\b"
    + AUX
    + r"\b|"
    + RECOMMEND
    + r"|\b(?:do not|don't|never|please|if you|here's how|the best (?:way|bet)|your best bet|it (?:is|would be) (?:wise|safer|important|best|worth)|is (?:wise|safer|recommended|mandatory|advisable|essential|a good idea)|be sure to|make sure|a good idea|are due|is due|last day to|deadline to|before you|ready to evacuate|how to (?:file|apply))\b"
)
CLOSED = r"\b(?:no longer (?:be )?(?:tak\w*|accept\w*|receiv\w*|avail\w*|open|eligible|offer\w*|process\w*|admitt\w*|issu\w*|operat\w*)|(?:is|are|was|were|has been|have been|remain\w*) (?:now |already |currently |temporarily )?(?:full|closed|over|expired|exhausted|unavailable|discontinued|suspended|filled|at capacity)|(?:program|fund|grant|shelter|office|applications?|deadline|window|enrollment|center|site|registration|offer) (?:has |have |had |already )?(?:closed|passed|ended|expired|ran out|lapsed|filled up|sold out)|(?:deadline|window) (?:has |had )?(?:passed|expired|ended|lapsed)|ran out of (?:funds|money|supplies)|stopped accepting|not accepting|cannot (?:apply|enroll|register) (?:now|anymore)|there (?:are|is) no (?:more )?(?:spaces?|slots?|funds?|places?|openings?)|all (?:appointments|slots|spaces|beds) (?:are |have been )?(?:taken|booked|filled)|fully booked|applications? (?:have |had )?(?:ended|ceased))\b"
REMOVED = r"\b(?:do not|don't|does not|doesn't|no longer|will not|won't|need not|not) (?:have|need|require|be required) to\b|\b(?:no longer (?:required|necessary|mandatory)|not required to|needn't|need not|not necessary to|(?:lifted|rescinded) (?:the |an )?(?:order|advisory))\b"
PROPOSE = r"\b(?:proposal|proposed|proposing|pending approval|if (?:approved|passed|adopted)|would (?:allow|permit|offer|enable|let)|bill (?:would|could|that)|under consideration|might someday|pushing for|not yet approved|hopes? to offer)\b"
GENERIC = r"\b(?:be (?:very |especially |extra )?(?:careful|safe|cautious|vigilant|aware|patient|alert|mindful|prepared)|stay (?:safe|vigilant|informed|alert|aware|connected|up to date|positive|strong|hopeful|patient|on top of)|keep an eye on|take care|exercise caution|beware of|be wary of|watch out for|watch for|think carefully|consider carefully|apply your knowledge|use good judgment|seek help|take precautions|pay attention|take action|remain (?:vigilant|calm|alert)|use caution|be on (?:the |your )?lookout)\b"
OFFTOPIC = r"\b(?:print subscribers?|digital subscribers?|unaffected by (?:the |this )?(?:wild)?fire|unrelated to (?:the |this )?(?:wild)?fire|prize|jackpot|lottery|finish line|marathon|start the race|yoga|memorial (?:concert|service)|vigil|santa(?! (?:monica|ana|clarita|barbara|cruz|fe|rosa|maria|clara|paula|catalina))|circulation desk|digital edition|subscribe|newsletter|letters? to the editor|email to the editor|news tips?|share your story|leave a comment|film festival|sports team|concert tickets?|street sweeper|recipe|birthday party|photo contest|annual parade|file the photos in a folder)\b"
NEWSJOB = r"\b(?:jobs? page|(?:is|was) hiring|apply (?:to|for) (?:the |a |an )?(?:fema )?(?:job|position|work)|open positions?|hiring temporary|careers? page|to work for fema|hiring (?:fair|event))\b"
SERVICENOUN = r"\b(?:coats?|clothes|winter gear|blankets?|cookware|storage lockers?|school bags?|lodging|rent supplements?|replacement goods|ticket\w*|laptops?|backpacks?|tutoring|school supplies|equipment|furnishings|training|coaching|mentoring|childcare|care|tuition|boarding|supplements?|travel|rent relief|savings|relocation|reimbursement|refunds?|transportation|emergency lodging|translation|interpretation|fee waivers?|allowances?|passes|replacement costs|funds?|aid packages?|cash awards?|beds?|shelter|advice|subsidies|subsidy|bedding|beds?|wheelchairs?|referrals?|laundry|showers?|stipends?|allowances?|credits?|clothing|showers?|cots?|services?|relief|aid|assistance|benefits?|subsid\w*|meals?|food|boxes|food pantr\w*|supplies|housing|grants?|counseling|day ?care|child ?care|programs?|shelter|workshops?|clinics?|walk.ins?|water|bottles|kits?|sand ?bags?|masks?|respirators?|showers?|diapers|clothing|equipment|cleaning supplies|consultations?|testing|tests?|free [\w-]+|classes|drop.in|help|pick ?up|cent(?:er|re)s?|sessions?|vouchers?|furniture|transportation|rides?|documents?|lawyers?|attorneys?|advice|tools?|appointments?|replacement|checks?|distribution|hotline|loans?|permits?)\b"
SERVICE = r"\b(?:cutoff|cut.off date|deadline|last day|closing date|expires?|ends?|access to|runs? through|finishes|closes?|available|availability|availability of|open(?:ed|s)?|offering|offers?|offered|providing|provides?|provided|giving (?:out|away)|gives? (?:out|away)|hand(?:s|ing)? out|distribut\w*|ready for|free|no.cost|no charge|on hand|on site|being held|on offer|can (?:get|receive|access)|may (?:get|receive|qualify|be eligible)|eligible for|qualif\w* for|can be (?:found|obtained)|runs?|scheduled|welcomes?|deadline for|signups?|in stock|still has|available to)\b"
TIME = r"\b(?:(?:from |until |through |before |on |by |after |between |this |next |every )?(?:(?:mon|tues?|wed(?:nes)?|thu(?:rs)?|fri|sat(?:ur)?|sun)(?:day)?s?|today|tonight|tomorrow|weekends?|noon|midnight|every (?:morning|evening|afternoon)|(?:the )?(?:end|start|middle) of (?:this|next) (?:week|month)|(?:for|within|another|the next) [0-9]{1,3} (?:days?|weeks?|hours?)|(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday) (?:morning|afternoon|evening)|(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\.? \d{1,2}(?:,? 20\d\d)?|\d{1,2}(?::\d\d)?\s*(?:a\.?m\.?|p\.?m\.?)|\d{1,2}/\d{1,2}(?:/\d{2,4})?|daily|weekdays?|this week|next week|(?:[12]?\d|3[01])(?:st|nd|rd|th)? (?:of )?(?:january|february|march|april|may|june|july|august|september|october|november|december)))\b"
PLACE = r"\b(?:at|in|outside|inside|from|to|visit|near|across from|behind) (?:the |your |any |a |an )?(?:\d{1,5} [\w .-]{1,45}?(?:street|road|boulevard|drive|avenue|lane|way|blvd|ave|st|dr|rd|plaza|hwy|highway)\b|(?:[\w\'’.-]+ ){0,4}(?:library|hall|centre|center|clinic|station|college|office|church|shelter|school|site|pantry|gym|campus|park|kiosk|auditorium|temple|rose bowl|food bank|credit union|booth|counter|desk|lot|hubs?|depots?|warehouses?|district headquarters|community room|fairgrounds|courthouse|chapel|plaza|market|headquarters|parking lot|annex|entrance|gate|kitchen|ward|clinic|port|pavilion|arena|depot|post|square|tent|fairground|mobile unit|van|yard|house|stand|booth|lot|lobby|hallway|desk|theatre|theater|basement|conference room|window [a-z0-9]|room [a-z0-9]+|station #?\d+)s?\b)|\b\d{1,5} [a-z][\w .-]{1,32} (?:street|road|boulevard|drive|avenue|lane|way|blvd|ave|st|dr|rd|hwy)\b"
PHONE = r"(?<![\w$])(?:(?:\+?1[ .-]?)?(?:\(\d{3}\)|\d{3})[ .-]?\d{3}[ .-]?\d{4}|211|311|911|988)(?![\w,]?\d|\w)"
SITE = r"(?:https?://|www\.)[^\s\]\)]+|(?<![@\w])(?:[\w-]+\.)+(?:gov|org|com|edu|us|net|la)(?:/[\w\-./?=#%]*)?"
EMAIL = r"[\w.+-]+@[\w.-]+\.[a-z]{2,}"


def related_time(s):
    # 只在分句内找可能描述服务的日时，剔除报道、访问、发布时间和灾害纪念日。
    for m in re.finditer(TIME, s, re.I):
        before = clean(s[max(0, m.start() - 85) : m.start()])
        after = clean(s[m.end() : m.end() + 92])
        cue = clean(m[0])
        if has(
            r"^\s+(?:edition|issue|printing|press release|newspaper|paper|bulletin|budget|circular|column|report|interview|memo|newsletter|announcement|update|dispatch|vote|meeting)\b",
            after,
        ):
            continue
        if has(r"\b(?:the )?(?:last|final|first|second|third|fourth) $", before) and has(
            r"^\s+(?:of|in) (?:this month|next month|the month|january|february|march|april|may|june|july|august|september|october|november|december)",
            after,
        ):
            ext = extract(
                r"\b(?:the )?(?:first|last|final|second|third|fourth) (?:monday|tuesday|wednesday|thursday|friday|saturday|sunday) (?:of|in) (?:this month|next month|the month|january|february|march|april|may|june|july|august|september|october|november|december)",
                s,
            )
            if ext:
                return ext
        if (
            has(r"^(?:mon|tue|tues|wed|wednes|thu|thur|thurs|fri|sat|satur|sun)s?$", cue)
            and not has(
                r"\b(?:by|on|next|until|through|before|closes?|ends?|to|every|deadline|after|due|open|from|last day)\s*$",
                before,
            )
            and not after.startswith(".")
        ):
            continue
        if (
            has(r"\b(?:last|prior|previous)\s*$", before)
            and has(r"\b(?:last|previous)\b", before)
            and not has(
                r"^\s+(?:in|of) (?:january|february|march|april|may|june|july|august|september|october|november|december)",
                after,
            )
        ):
            continue
        if has(
            r"\b(?:on the morning of|as of|reported|interviewed|printed|published|spoke|wrote|asked|said|announced|recalled|explained|noted|told reporters|confirmed|testified|voted|signed|approved|declared|added|met|toured|was quoted|issued|issued a statement|post dated|report dated|interviewed|speaking|issued a notice|in an interview|announced in a statement|disclosed|learned|revealed|recorded|the article ran|posted a notice|began burning|broke out|burned|started|visited|updated|during a briefing|in a statement)(?: (?:on|late|early|last|the|reporters|this|at|as recently as)){0,3}\s*$",
            before,
        ) and not has(r"^(?:until|by|through|before)\b", cue):
            continue
        if has(
            r"^\s*,?\s*(?:(?:the|a|an|a county|city|county|fire|local|health|federal|state|la|countywide|citywide|assistance|newspaper|newspapers|outlet|network|station|reporter|emergency|disaster|department|california|mayor|county.s|of|officials?|news|fema|official|president|council|board|office|spokesperson|press|conference|spokeswoman|reporter|agency|director|staff|sheriff|crews?)\s+){0,7}(?:announced|said|told|confirmed|spoke|reported|wrote|approved|recalled|met|voted|issued|interviewed|published|released|tweeted|posted|explained|added|declared|held a (?:press|briefing)|broke out)\b",
            after,
        ):
            continue
        if has(
            r"\b(?:the )?(?:fire|wildfire|blaze|storm|disaster|orders?) (?:of|from|on|that began|that started) $",
            before,
        ) or has(
            r"^\s+(?:wildfires?|fires?|storm|earthquake|disaster|news reports?|news conference|news release|report|press release|interview|briefing|announcement)\b",
            after,
        ):
            continue
        if has(r"^(?:this|next|every) (?:day|week)$", cue) and has(
            r"\b(?:interview|reported|wrote)\b", before
        ):
            continue
        return m[0].strip(".,;")
    return ""


def access(s):
    kinds = []
    for name, pat in [
        ("place", PLACE),
        ("time", TIME),
        ("phone", PHONE),
        ("website", SITE),
        ("email", EMAIL),
        (
            "channel",
            r"\b(?:online|by (?:mail|phone|text|email|appointment)|in person|via (?:the )?(?:app|portal)|walk.ins?|without (?:an )?appointment|on (?:the |its )?website)\b",
        ),
    ]:
        u = related_time(s) if name == "time" else extract(pat, s)
        if u:
            kinds.append((name, u.strip(".,;")))
    result = dict(kinds)
    # 具名联络人须能识别，笼统的“请咨询工作人员”不构成明确入口。
    person = re.search(
        r"\b(?:through|via|from|contact|with)\s+(?:the |a |an )?(?:[\w’\x27-]+ ){0,5}(?:liaison|coordinator|representative|counselor|manager|navigator|officer|contact|director|organizer|caseworker|agent)\b[,: ]+\s*([A-Z][a-zA-Z’\x27-]+ [A-Z][a-zA-Z’\x27-]+)\b",
        s,
    )
    if person:
        result["contact"] = person[0]
    elif has(
        r"\b(?:via|through|at|on)\b.{1,55}\b(?:online portal|registration portal|application portal|reservation line|hotline|recovery desk|help desk)\b",
        s,
    ):
        result.setdefault(
            "channel",
            extract(
                r"\b(?:via|through|at|on)\b.{1,55}\b(?:online portal|registration portal|application portal|reservation line|hotline|recovery desk|help desk)\b",
                s,
            ),
        )
    pathway = extract(
        r"\b(?:online|relief|registration|application|booking|reservation|tenant|service|official|county|recovery|aid) (?:portal|website|app|platform|site|helpline)\b",
        s,
    )
    if pathway:
        result.setdefault("channel", pathway)
    if "place" in result:
        # 报道、记者会场所与服务入口分别处理。
        if has(
            r"\b(?:at|near|in|to)\b.{0,42}\b(?:press conference|briefing|announcement|meeting|newsroom|interview|hearing)\b",
            result["place"],
        ):
            result.pop("place")
        elif (
            has(
                r"^(?:outside |at |near |in )?.{0,55}\b(?:told reporters|announced|issued|said|discussed|spoke)\b",
                s,
            )
            and s.lower().find(result["place"].lower()) < 60
            and has(r"^(?:at|in|outside|near)\b", s)
        ):
            result.pop("place")
    # 短号码先要有联络词。避免把数量、金额和邮编识别成电话。
    if (
        result.get("phone", "").isdigit()
        and len(result.get("phone", "")) == 3
        and not has(
            r"\b(?:call|dial|phone|text|contact|hotline|helpline|reach|via|at|number|by|service|connect)\b",
            s,
        )
    ):
        result.pop("phone")
    match = re.search(
        r"\b(?:text|sms|send (?:a |the )?(?:text|message)|message)\b.{0,26}?(?<![\w$])(\d{5,6})(?!\w)",
        s,
        re.I,
    )
    if match:
        result.setdefault("phone", match[1])
    return result


def flags(s):
    if has(
        r"\b(?:donat\w*|contribut\w*|give|give to|send|bring|drop off|chip in|pitch in|support|give blood|raise money|organize|hold|look up a charity|check a charity)\b.{0,68}\b(?:blood|red cross|money|cash|cards?|fund|clothes|supplies|toys?|gifts?|donation|clothing|diapers?|goods|charity|causes?|drive|fundraiser|bake sale|food|blankets|items?)\b|\b(?:donations? (?:are |is )?(?:needed|welcome|accepted|encouraged)|donate|donating|charit\w+|fundrais\w+|chip in|cash donations?|donations? to|text redcross|bake sale|gift buys|stop bringing)\b",
        s,
    ) and not has(
        r"\b(?:pick up|collect|receive|reserve|request|can get|available|take home|be reserved)\b.{0,36}\b(?:donated|donations|clothing|cards|goods|toys)\b",
        s,
    ):
        return "K-PUB1-01"
    if has(
        r"\b(?:volunteer(?:ing|s)?|lend a hand|be a helper|guest room|to help(?: out)?\b|help (?:your|a|older|affected|their) neighbors?|foster (?:pets?|a[n]? \w+)|check (?:in )?on (?:your |the |an |older )?(?:couple|neighbors?)|look in on|neighbors to medical appointments|sift with us|report a found|serve meals|help out|host a family|sign up to help)\b",
        s,
    ) and not has(
        r"\b(?:volunteer (?:crews?|attorneys?|lawyers?|teams?).{0,38}(?:are|help|available)|(?:ask|request|call|apply|sign up for).{0,52}volunteer (?:crews?|help|assistance)|to help (?:with|pay|cover|you|your|them)|help with (?:your|their) (?:own )?case)\b",
        s,
    ):
        return "K-PUB2-01"
    if has(
        r"\b(?:hearings?|testify|public comment\w*|written comments?|send comments?|your comments?|comment on|community meeting|speak at|town hall|petition|weigh in|association meeting|council meeting|supervisors meeting|tenants? union|take part in|rally|survey|urge them|push for (?:a vote|a change|more|a bill|a policy)|press the county|advocate for|give feedback|voice (?:your|their)|protest)\b",
        s,
    ) and not has(
        r"\b(?:case|claims? questions?|(?:your|their) (?:own )?application|help with|one.on.one|personal assistance|for your household|matches? (?:you|them)|to get help)\b",
        s,
    ):
        return "K-PUB3-01"
    return ""


ACT = r"(?:apply|register|submit|file|sign|send|bring|test|check|call|email|text|visit|pick up|get|wash|wear|keep|contact|use|see|hire|ask|seek|request|appeal|report|document|clean|wet|collect|join|go|donate|give|avoid|evacuate|buy|pay|make|stay|attend|check|return|opt|turn|schedule|replace|leave|verify|choose|arrange|order|book|forward|look|write|save|photograph|upload|enroll|take|find|protect|remove|clear|do not|don't|never|pack|move|share|put|listen|defer|postpone|delay|open|hang|prepare|wait|walk away|read|consult|remain|cover|follow|notify|record|restock|learn|type|enter|tap|boil|mark|cancel|vacate|reach|turn off|shut off|receive|volunteer|help|download|drop|show|stop|warn|keep|talk|limit|confirm|use|discard|be ready|authorize|file|answer|complete|claim|contest|reopen|flag|renew|reserve|collect|obtain|refill|hand over|pledge|contribute|post|challenge|provide|fax|mail|update|correct|change|compare|mail in|fill out|seek|record|verify|submit|return|decline|choose|ask about|sign up|pick out|speak|retain|follow up|hold|label|put|enable|fill|enlist|install|stock|switch|store|gather|apply|protect|mist|push|load|stick with|pack|make|carry|swap|tarp|board up|buckle up|keep|consider|alert|send|interview|challenge|install|know|give|obtain|hire|pick|sit in|walk in|cash in|swing by|stop by|harden|dig out|tape|clear out|stack|shovel|shut|lay|listen|pair|log in|wrap|write down|collect|clean up|shower|label|read|respond|photograph|open|refuse|print|talk|dispose|speak|decline|withhold|demand|withdraw|resubmit|return|repair|install|insist|document|archive|confirm|borrow|countersign|obtain|photo ?copy|renew|extend|insure|test|sample|present|appeal|request|advise|double check|order|glove up|avoid)"


def parts(s):
    # 默认保留一个动词支配的并列宾语，以及同一动作的替代渠道。
    boundary = (
        r"(?:\s*[;]\s*|\s*,?\s+(?:but|whereas|while|however|yet|although|instead)\s+|\s*,?\s+(?:and|or|then|and then)\s+(?=(?:(?:also|still|now|please)\s+)?(?:"
        + ACT
        + r"\b|(?:"
        + AUX
        + r")\b|(?:the |other )?(?:[a-z-]+ ){0,5}(?:"
        + AUX
        + r"|is (?:open|accepting|available|offered)|are (?:open|available|offered))\b))|,\s+(?=(?:please\s+)?(?:"
        + ACT
        + r")\b))"
    )
    start = 0
    for m in re.finditer(boundary, s, re.I):
        left = s[start : m.start()].strip()
        right = s[m.end() :].strip()
        if not left or not right:
            continue
        if (
            m[0].strip().lower() in ("and", "or")
            and not has(SIGNAL, left)
            and has(r"\b(?:grant|loan|fund|program|offer|service|subsidy|benefits?|aid)\b", left)
            and has(
                r"\b(?:grant|loan|fund|program|offer|service|subsidy|benefits?|aid)\b.{0,15}\b(?:are|were|will be)\b",
                right,
            )
        ):
            continue
        if m[0].strip().lower() == "yet" and has(r"\bnot$", left):
            continue
        if has(
            r"\b(?:call|visit|text|phone|email|e-mail|apply online|register online|write|call or visit|gloves|mask|online|file by mail)$",
            left,
        ) and has(r"^(?:call|visit|text|email|write|in person|by mail|phone)\b", right):
            continue
        if (
            has(
                r"^(?:if|when|unless|before|after|until|to (?:apply|receive|claim)|in order to|for (?:more |further )?(?:help|information))\b",
                left,
            )
            and "," in m[0]
        ):
            continue
        if (
            has(
                r"\b(?:masks?|gloves?|money|canned food|nonprofits?|parents|landlords|homeowners|renters|residents|sba|fema|programs?|tenants|families|volunteers?|businesses|officials?|employers|owners|homeowners and tenants)$",
                left,
            )
            and re.match(r"^(?:and|or)$", m[0].strip(), re.I)
            and not has(r"^(?:" + ACT + r")\b", right)
            and not has(SIGNAL, left)
        ):
            continue
        if re.search(r"^(?:if|when|until|as soon as|before)\b", right, re.I):
            continue
        if (
            has(r"\b(?:crews?|authors?|teams?|the agency) (?:is|are) (?:here|on site)$", left)
            and "and" in m[0].lower()
        ):
            continue
        if has(r"\b(?:must|should|can|please|and|of|will|you|next)\s*$", left) and len(left.split()) < 4:
            continue
        a, b = spanstrip(s, start, m.start())
        if a < b:
            yield a, b
        start = m.end()
    a, b = spanstrip(s, start, len(s))
    if a < b:
        yield a, b


def actor_agency(s):
    # 以行为发出者为准。谁提出建议与谁按建议执行分开。
    if has(
        r"\b(?:nonprofits?|lenders?|banks?|developers?|employees?|officials?|charities|employers?|housing providers?|service providers?|insurance companies|school districts?)\b\s+(?:can|must|may|should|need to|have to)\b",
        s,
    ):
        return True
    if has(
        r'^[\s"“‘*•\-\d.):]*(?:know|file|obtain|submit|request|apply|mail|keep|wear|turn|evacuate|alert|call|visit|write|contact|bring|show|review|ask|read|save|report|check|pick|schedule|order|test|take|give|wash|fill|offer|choose|provide|register|donate|go|enroll|protect|inform|seek|pay|pick up|sign|send|inspect|document|change|use)\b',
        s,
    ) and not has(
        r"^(?:ask|tell|advise|order) (?:the |an? )?(?:agency|county|city|officials?|government|staff|department) to\b",
        s,
    ):
        return False
    if has(
        r"^(?:the )?(?:utility|rescue|fire|repair|recovery|relief|response|cleanup|search|road|facility|building|support|construction) (?:staff|crews?|officials?|workers?|teams?|officers?)\b.{0,35}\b(?:are|will|did|have|has|reached|made|plan|can|may|must|repaired|responded|were|should)\b",
        s,
    ) and not has(r"\b(?:families|households|people|you|residents) (?:can|may|must|should)\b", s):
        return True
    if has(
        r"\b(?:district staff|city staff|public works department|board members|management company|deputies|emergency crews|building department|crew members|hospitals?|the agency|the city|state offices?|the city council|the team|staff members?|insurance companies|the fire department)\b.{0,30}\b(?:shall|must|may|should|will|can|needs? to|has to|have to|test|build|inspect|purchase|release|provide|repair|enforce|install|replace|remove)\b",
        s,
    ) and not has(
        r"\b(?:residents?|families|tenants?|people|applicants?|households?|residents?|you|they|homeowners?)\s+(?:should|may|can|must|to|need|would|will be able to)\b",
        s,
    ):
        return True
    if has(
        r"^(?:the (?:last day|deadline|only way)|applications?|enrollment|registration|forms?|claims?|the application)\b",
        s,
    ):
        return False
    if has(
        r"\b(?:if|when|once|after|provided) (?:you|residents|homeowners|renters|families|owners|tenants)\b.{0,32}\b(?:"
        + ACT
        + r")\b",
        s,
    ):
        return False
    if has(r"^(?:if|when|until|before|after)\b.{1,96},\s*(?:" + ACT + r")\b", s):
        return False
    if has(
        r"\b(?:you|renters?|owners?|families|people|evacuees?|residents?|homeowners?|survivors?|policyholders?|parents?|borrowers?|applicants?|tenants?|households?|evacuees?)\b.{0,65}\b(?:can|may|should|must|have to|need to|are required to)\b",
        s,
    ) and not has(r"\b(?:business|businesses|company|shop|restaurant|store|park) owners?\b", s):
        return False
    if has(
        r'^[\s"“•\-\d.):]*(?:ask|ask about|dial|fax|file|show|pull|save|retain|talk|have|keep|attach|look up|type|tell|check|approach|contact|request|schedule|join|track|reach out|turn|consult|wait|refuse|never|use|visit)\b',
        s,
    ) and not has(
        r"^(?:ask|tell|have) (?:an? |the )?(?:official|agency|county|city|state|staff|utilities|government)\b",
        s,
    ):
        return False
    if has(r"^(?:a call|a visit|a letter|a text|a request) to\b", s):
        return False
    if has(
        r"^(?:type|find|enter|cover|remain|keep|call|have|bring|write|send|board up|follow|read|check|consult|contact|walk|enroll|wear|mail|attach|archive|register|take|look|order|use|seek|beware|go|notify|keep|consider|visit|turn|request|fill|apply)\b",
        s,
    ):
        return False
    if has(
        r"^(?:the |an? )?(?:person|family|resident|child|renter|survivor|homeowner|family member|families|applicant|owner|worker|people|those|anyone|individual|household|tenant)s?\b",
        s,
    ) and not has(
        r"\b(?:told|tells|urges|asked|asks|wants) (?:the )?(?:county|agency|city|fema|state|government)\b",
        s,
    ):
        return False
    if has(
        r"\b(?:who|that|once|if|when)\s+(?:they |you )?(?:file|submit|apply|request|enroll|visit|call|sign|bring|register|fill|ask|contact|replace|reserve|pick)\w*\b",
        s,
    ):
        return False
    segment = s
    marker = re.search(RECOMMEND, s, re.I)
    if marker and not has(r"^(?:that |to )?$", s[marker.end() :]):
        segment = s[marker.end() :].lstrip(" ,:").lstrip('"“')
    if re.search(
        r"(?i)\b(?:you|your|households?|families|homeowners?|residents?|renters?|tenants?|survivors?)\b.{0,35}\b(?:and|or)\b.{0,22}"
        + AGENCIES,
        segment,
    ):
        return False
    if has(r'^(?:[“"\']?\s*)?(?:please )?' + ACT + r"\b", segment):
        return False
    subject = re.split(r"\b" + AUX + r'\b|[“":,]', segment, maxsplit=1, flags=re.I)[0]
    if has(AGENCIES, subject) and not has(
        r"\b(?:homeowners?|renters?|families|policyholders?|households?|tenants?|you|survivors?|residents?)\b",
        subject,
    ):
        return True
    return bool(
        has(
            r"^(?:that\s+)?(?:the\s+)?(?:county|city|agency|crews?|department|staff|contractors?|parks? managers?|government|landlords?|business owners?|restaurant owners?)\b",
            segment,
        )
        and not has(
            r"\b(?:homeowners?|residents?|renters?|you|survivors?|people|owners?)\s+(?:can|must|should|may|to)\b",
            segment,
        )
    )


def imperative(s, lex):
    v = re.sub(r'^[\s"“‘*•\-\d.):]*', "", s.lower()).strip()
    v = re.sub(
        r"^(?:please|always|first|and|now|also|instead|immediately|next|finally|then|remember to|be sure to|try to)\s+",
        "",
        v,
    )
    if not v:
        return False
    if has(
        r"^(?:repair|recovery|response|support|relief|rescue|clean ?up|removal|building|test|construction|search|fire|safety|inspection|utility|aid) (?:crews?|staff|offices?|officials?|workers?|teams?|firms?|specialists?|agency|costs?|rates?|tools?|personnel|efforts?)\b|^(?:demand|use|costs?|rent|supply|support|repair|appeal|claim|notice|warning|request|orders?) (?:has|have|will|was|is|were|are|could|may|would)\b",
        v,
    ):
        return False
    if has(
        r"^(?:state regulators|free |the |a |an |applications? |it |they |residents |your |our |local |community |fire |public |officials |owners |their )",
        v,
    ):
        return False
    w = v.split()[0].strip(",.!?")
    return bool(
        (has(r"^" + ACT + r"\b", v) or w in lex.initials)
        and not has(
            r"^(?:support|visits?|checks?|help|grant|aid|offer|relief|claim|care|mail|free|rent|fund|return|test|access|contact|pay|supply|service|calls?|use|report|drive|shelter|drop|travel|phone|fire|water|pick.up) (?:is|has|was|will|can be|for|at|centers?|information|hours|program|applications?|forms?|requests?|times?|restrictions?|services?|deadline|lines?|records?)\b",
            v,
        )
    )


def details(s):
    a = access(s)
    ch = []
    if "phone" in a or has(r"\b(call|phone|dial|text|hotline|helpline)\b", s):
        ch.append("phone/text")
    if "website" in a or has(r"\b(online|website|portal|upload|webpage|web site)\b", s):
        ch.append("website")
    if "contact" in a:
        ch.append("named contact")
    if "email" in a or has(r"\be-?mail\b", s):
        ch.append("email")
    if "place" in a or has(r"\b(?:in person|walk.in|visit)\b", s):
        ch.append("in person")
    if has(r"\b(?:mail|postal|send by post)\b", s) and not has(r"\be-mail\b", s):
        ch.append("postal")
    when = a.get("time", "")
    d = extract(
        r"\b(?:by|through|until|before|no later than|due|deadline|last day|ends?|closes?)\b[^.\n;]{0,54}",
        s,
    )
    is_deadline = bool(
        when
        and (
            (d and when.lower() in d.lower())
            or has(
                r"\b(?:deadline|last day|final day|last chance|due (?:on|by)|apply by|ends? on|closing date|expires?|have until|cutoff|cut.off date|ends?|closes?|no later than)\b",
                s,
            )
        )
    )
    date = when if is_deadline else ""
    issuer = extract(
        r"\b(?:officials?|scientists?|experts?|doctors?|physicians?|authorities|the governor|deputies|a spokesperson|the sheriff|FEMA|the county|health department|insurance commissioner|the red cross|volunteers?|tenant advocates?)\b(?=.{0,22}\b(?:say|said|told|recommend|advise|urge|warn|note|add)\w*)",
        s,
    )
    prov = extract(
        r"\b(?:FEMA|SBA|IRS|the Red Cross|Pasadena Humane|LAFLA|SoCalGas|Edison|county assessor|CalFresh|USPS|LA County|the county|their insurer|your insurer|the insurer|county health department|the city|school district)\b",
        s,
    )
    who = extract(
        r"\b(?:homeowners?|parents?|schoolchildren|students?|renters?|tenants?|policyholders?|pet owners?|older (?:people|adults|survivors)|immigrants?|workers?|uninsured|disabled (?:people|residents)|drivers?|swimmers?|children|families|survivors?|residents?|evacuees?|home owners?|people)\b",
        s,
    )
    return dict(
        access=a,
        channel="|".join(ch),
        time=when,
        deadline=date,
        provider=prov,
        advice_from=issuer,
        who=who,
    )


def anchor_item(s, k, rx, lex, hits):
    # 返回动作单位的最短可读范围。代词补足的来源由 support 坐标另存。
    h = next((h for h in hits if h["core"] == k and h["route"] != "trace_only"), None)
    m = re.search(rx, clean(s), re.I) if rx else None
    if m:
        return m.span()
    if h:
        return min(h["start"], h["obj_start"]), max(h["end"], h["obj_end"])
    m = lex.guide.get(k)
    if m:
        g = m.search(s)
        if g:
            return g.span()
    a, b = spanstrip(s, 0, len(s))
    while b > a + 1 and s[b - 1] in '.!?,”"':
        b -= 1
    return a, b


def choose_core(s, hits, lex, service=False):
    t = plain(s)
    if has(r"\b(?:reunite|locate|find|reclaim|claim|retrieve)\b.{0,32}\b(?:dog|cat|pet|animal)\b", t):
        return "K-R14-01"
    if has(r"\b(?:test|monitor|inspect|certified)\w*\b.{0,32}\basbestos\b", t):
        return "K-R03-03"
    if (
        has(r"\b(?:food|meals?|groceries|food boxes|free drinking water|bottled water)\b", t)
        and has(
            r"\b(?:free|get|collect|pick up|available|receive|distribution|residents can get|obtain)\b",
            t,
        )
        and not has(r"\b(?:store|discard|unsafe|avoid|throw away|tap water)\b", t)
    ):
        return "K-R06-06"
    if has(
        r"\b(?:diapers?|furniture|blankets?|hygiene kits?|clothing|toys?|household goods|household supplies|baby supplies)\b",
        t,
    ) and has(
        r"\b(?:relief|donated|free|available|reserve|distribut\w*|collect|receive|pick up|obtain)\b", t
    ):
        return "K-R06-08"
    if has(r"\b(?:volunteer|volunteers|voluntary|sift\w*|team rubicon)\b", t) and has(
        r"\b(?:cleanup|clean up|debris|lot clearing|ash|sifting|rubble|keepsakes?)\b", t
    ):
        return "K-R04-04"
    if has(r"\b(?:mortgage relief|lender|forbearance)\b", t) and has(
        r"\b(?:loan|payment|mortgage|forbearance)\b", t
    ):
        return "K-R09-03"
    if has(r"\b(?:misfortune and calamity|county assessor|property tax|reassessment)\b", t):
        return "K-R09-01"
    if has(
        r"\b(?:college|school|preschool|after school) (?:supplies|registration|enrollment|backpacks)|school district|school transfer\b",
        t,
    ) and not has(r"\b(?:care|childcare|day care)\b", t):
        return "K-R15-01"
    if has(r"\b(?:section 8|rental assistance|rent relief|rental aid)\b", t):
        return "K-R07-02"
    if has(r"\b(?:pull|withdraw|opt out of|revoke|cancel)\b.{0,52}\b(?:right of entry|roe)\b", t):
        return "K-R04-02"
    if has(r"\b(?:tenants?|renters?)\b.{0,45}\b(?:ask|request|demand|contact|notify)\b", t) and has(
        r"\b(?:landlords?|repairs?|smoke damaged units?|rental units?)\b", t
    ):
        return "K-R07-03"
    if has(r"\b(?:evacuation kit|go bag|medicine and passports|emergency kit|pack your bag)\b", t):
        return "K-R01-07"
    if has(
        r"\b(?:leave|exit|evacuate|vacate|get out of|flee)\b.{0,38}\b(?:area|zone|home|canyon|town|now|immediately)\b",
        t,
    ):
        return "K-R01-01"
    if has(r"\b(?:re ?enter\w*|move back|return home|go back)\b", t) and not has(
        r"(?:proof|identification|residency|checkpoint|before going)", t
    ):
        return "K-R02-01"
    if has(r"\b(?:fema|sba)\b", t):
        if has(r"\b(?:tax form|income tax|return deadline|declaration number on your return)\b", t):
            return "K-R09-02"
        if has(r"\b(?:temporary housing|shelter|hotel voucher)\b", t) and not has(
            "rental assistance", t
        ):
            return "K-R07-01"
        if has(
            r"\b(?:appeal|denial|disagree|decision|track|case status|determination|own applications?|status of|an update|turned you down|update your|change your)\b",
            t,
        ) and not has(r"\bsba\b", t):
            return "K-R06-03"
        if has(
            r"\b(?:fax|provide|mail|submit|give|send|upload|bring)\b.{0,74}(?:documents?|evidence|photos?|proof|paperwork|bills?|identification|copies|copy|records?|settlement|receipts?|letter|deed|lease)",
            t,
        ):
            return "K-R06-02"
    if (
        has(r"\b(?:loan|loans)\b", t)
        and has(r"\b(?:apply|applying|application|register|request|disaster)\b", t)
        and not has(r"\b(?:sba|fema|mortgage|business|school|college)\b", t)
    ):
        return "K-R06-04"
    if (
        has(r"\b(?:grant|relief|aid|assistance)\b", t)
        and has(
            r"\b(?:apply for|apply to|sign up for|request|register for)\b (?:an? |the |free )?(?:aid|assistance|relief|disaster relief|emergency relief)\b",
            t,
        )
        and not has(
            r"\b(?:fema|sba|rental|rent|unemployment|legal|food|housing|loan|disasterassistance)\b", t
        )
    ):
        return "K-R06-07"
    if has(r"\b(?:test|schedule|order|request)\w*\b.{0,42}blood lead|lead level", t):
        return "K-R10-03"
    if has(r"\b(?:vet|veterinar\w+|pet food|feed|pet medication)\b", t):
        return "K-R14-02"
    if has(r"\b(?:license|licence|id|identification)\b.{0,45}checkpoint", t):
        return "K-R02-02"
    if has(
        r"\b(?:status|track|progress|hotline|update|check on)\b.{0,60}(?:debris|right of entry|cleanup)",
        t,
    ):
        return "K-R04-03"
    if has(r"team rubicon|volunteer cleanup|sifting team", t):
        return "K-R04-04"
    if has(r"\b(?:helmet|masks?|gloves?|respirators?)\b", t) and has(
        r"pick up|obtain|collect|get free|free masks", t
    ):
        return "K-R03-01"
    if has(r"(?:get|pick up|receive|collect).{0,27}(?:bottled water|case of water|food boxes)", t):
        return "K-R06-06"
    if has(r"\b(?:central air|hvac|air purifiers?|air filters?|close windows|air conditioning)\b", t):
        return "K-R03-08"
    if has(
        r"\b(?:pets?|cats?|dogs?|children|kids?)\b.{0,32}\b(?:ash|indoors|burned|debris)\b", t
    ) and has(r"\b(?:keep|play|let)\b", t):
        return "K-R03-10"
    if has(r"\b(?:tow|tow(?:ed)? car|vehicles?|driv\w* pass|transit|temporary rides?)\b", t) and not has(
        "claims?|insurance", t
    ):
        return "K-R06-10"
    if has(
        r"\b(?:photos?|list|inventory|receipts?|records?)\b.{0,30}\b(?:damage|loss\w*|your insurer|destroyed)\b",
        t,
    ):
        return "K-R05-02"
    if has(r"\b(?:renters?|tenant) (?:insurance|polic\w+)\b", t) and not has(
        r"\b(?:file|start|submit)\w*.{0,28}claim", t
    ):
        return "K-R05-07"
    if has(r"\b(?:calassist|mortgage payments?|forbearance)\b", t):
        return "K-R09-03"
    if has(
        r"\b(?:enrollment|sign up|apply|registration|requests?)\b.{0,48}\b(?:free|disaster|recovery) (?:child care|daycare)\b",
        t,
    ):
        return "K-R15-02"
    # 对象相同而程序目的不同的冲突，优先采用报道明确指定的目的。
    fixed = [
        ("R02-02", r"proof of (?:address|residen\w*)|show (?:your )?(?:id|identification)"),
        (
            "R05-08",
            r"(?:release|endorse|cash).{0,35}(?:insurance|settlement|check)|insurance (?:payout|proceeds)",
        ),
        (
            "R05-04",
            r"additional living expenses|living expenses|(?:request|ask for|seek|get).{0,16}advance|advance payment",
        ),
        (
            "R05-06",
            r"inventory waiver|claims? extension|(?:ask|request).{0,20}(?:insurer|insurance).{0,20}(?:waiver|extension|retest)",
        ),
        ("R05-05", r"department of insurance|insurance commissioner|disput\w* (?:the |a |your )?claim"),
        (
            "R05-02",
            r"receipts?|list of (?:what|your)|(?:document|photograph|record)\w* (?:your |the )?(?:loss\w*|damage\w*|belongings?|property|contents)|photos? of (?:your |the )?(?:damage|loss|property|home)",
        ),
        (
            "R05-01",
            r"(?:file|start|open|submit|lodge|make|filing|sending|report)\w*.{0,58}\b(?:claim|insurance|insurer)\b|claims? (?:with|to) (?:your )?insurer|claim forms?",
        ),
        ("R05-03", r"contact (?:the |your )?insurer|adjuster|insurer (?:s )?letter"),
        ("R15-02", r"child ?care|day ?care|after school|preschool"),
        (
            "R15-01",
            r"(?:enroll|register|transfer|school supplies).{0,40}(?:child|students?|school)|school enrollment",
        ),
        ("R03-10", r"(?:keep|bring).{0,28}(?:children|kids|pets).{0,30}(?:indoors|ash|inside|debris)"),
        ("R03-01", r"\b(?:masks?|respirators?|n95|gloves?|goggles?)\b"),
        (
            "R03-04",
            r"(?:soil|yard) (?:sample|test)|(?:test|screen|sample|inspect)\w*.{0,42}(?:soil|yard|garden dirt)",
        ),
        ("R03-06", r"\bwater (?:samples?|testing|tests?)\b|(?:test|screen|sample)\w*.{0,28}\bwater\b"),
        ("R03-05", r"(?:tap|bottled|drinking) water|boil (?:the |your )?water"),
        ("R03-13", r"\b(?:ocean|beach|swimmers|surf zone)\b"),
        (
            "R03-02",
            r"leaf blower|wet(?:ting)? (?:the )?ash|clean(?:ing)? (?:up )?(?:the )?(?:ash|soot)|dry sweep",
        ),
        ("R10-03", r"blood lead|blood tests? for lead"),
        ("R10-01", r"mental health|counseling|988|741741|your children about the fire|support line"),
        ("R09-04", r"legal (?:aid|advice|services|help|clinic)|volunteer attorneys"),
        ("R09-01", r"county assessor|property tax|property reassessment"),
        ("R09-03", r"mortgage|forbearance|home loan"),
        ("R09-02", r"\birs\b|casualty loss|file taxes"),
        ("R08-03", r"permit fee|fee waiver|fee deferral"),
        ("R04-03", r"debris hotline|debris.{0,20}status|status.{0,20}debris"),
        ("R04-02", r"(?:opt out|private).{0,20}debris|debris contractor"),
        ("R04-01", r"right of entry|roe form|debris removal"),
        ("R08-02", r"permit (?:center|centre|counter)|rebuild\w* (?:center|centre)"),
        ("R08-01", r"building permit|permit application|rebuild\w* permit|permit to rebuild"),
        ("R06-06", r"calfresh|food bank|emergency food|free (?:meals|groceries)"),
        ("R06-05", r"unemployment"),
        ("R06-04", r"\bsba\b|small business administration|disaster loan"),
        (
            "R07-02",
            r"housing assistance|rent(?:al)? (?:aid|grant|help|relief|assistance)|rental subsidies|funds? for rent",
        ),
        ("R07-04", r"eviction"),
        ("R06-03", r"appeal.{0,40}fema|fema (?:appeal|denial|status)"),
        ("R06-02", r"(?:files|documents|identity|proof).{0,24}fema|fema documents"),
        ("R06-01", r"fema|disasterassistance|federal disaster (?:aid|assistance)"),
        ("R06-07", r"\bgrant\w*|cash assistance"),
        (
            "R06-08",
            r"free (?:toys|furniture|diapers|clothing)|donated (?:furniture|goods)|pick up.{0,20}supplies",
        ),
        ("R06-11", r"job center|job training"),
        ("R12-05", r"missing (?:friend|relative|family)"),
        ("R12-03", r"case manag\w*"),
        ("R12-04", r"recovery group|support group"),
        ("R12-01", r"recovery center|assistance center"),
        ("R12-02", r"\b211\b|recovery website"),
        ("R13-01", r"license|licence|cslb"),
        ("R13-02", r"contractor.{0,25}(?:in full|cash)|written contract|down payment"),
        ("R13-03", r"scam|suspicious call|fake inspector|hang up|too good to be true"),
        ("R14-01", r"missing (?:cat|dog|pet)|pasadena humane|lost (?:cat|dog|pet)"),
        ("R02-04", r"downed power lines?|gas leak|live wires?"),
        ("R01-02", r"evacuation zone|zone map"),
        ("R01-04", r"alerts?|weather warning"),
        ("R01-06", r"sand ?bags?|wattles?"),
        ("R01-07", r"go ?bags?|evacuation kit"),
        ("R01-01", r"evacuat\w*|leave (?:the )?(?:area|zone|now)"),
        ("R01-03", r"road closure|closed roads?|highway"),
    ]
    # 先看办理目的，再看机构名。保险、贷款和补助申请各有不同的去向。
    if (
        has(r"\b(?:fire|burned|burnt|wildfire)\b", t)
        and has(r"\b(?:auto|cars?|automobiles?|vehicles?)\b", t)
        and has(r"\b(?:claims?|insurance)\b", t)
    ):
        return "K-R05-01"
    if has(
        r"\b(?:re enter|go back|return) (?:the |to the )?(?:evacuation|burn|fire|damaged|home|restricted|zone)",
        t,
    ):
        return "K-R02-01"
    if has(r"exten\w+.{0,25}(?:additional living|coverage|deadline|claim|insurer)", t):
        return "K-R05-06"
    if has(r"\b(?:asking|request|ask).{0,34}advance\b|\bale advance\b", t):
        return "K-R05-04"
    if has(r"\b(?:board up|broken windows?|tarp over)\b", t):
        return "K-R05-09"
    if has(r"\b(?:vehicle (?:replacement|assistance)|ride voucher|gas cards?|transportation help)\b", t):
        return "K-R06-10"
    if has(r"\b(?:utility|water|power|gas|propane|electricity)\b", t) and has(
        r"\b(?:shut\w*|turn\w*) .{0,28}off\b", t
    ):
        return "K-R11-02"
    if has(r"\b(?:wash|rinse|scrub)\w* .{0,20}(?:skin|eyes|hands|shoes|clothes|clothing)\b", t):
        return "K-R03-11"
    if has(r"\b(?:irs|tax)\b.*\b(?:fema|disaster number)\b|\bfema\b.*\btax form\b", t):
        return "K-R09-02"
    if has(
        r"\b(?:check|appeal|track|dispute|ask).{0,34}fema.{0,38}(?:case|status|update|denial|own application)\b",
        t,
    ):
        return "K-R06-03"
    if has(r"\b(?:aid claim|supervisor s office|aid hotline)\b", t):
        return "K-R06-09"
    if has(
        r"\b(?:approach|contact|call|phone|email|ask|notify|send) .{0,16}(?:insurer|claims adjuster)\b",
        t,
    ) and not has(
        r"\b(?:list|photos|claim form|living expenses|advance|request|extension|document|to file)\b", t
    ):
        return "K-R05-03"
    for key, pattern in fixed:
        if has(pattern, t):
            return "K-" + key
    hs = [h for h in hits if h["route"] != "trace_only" and not h["core"].startswith("K-PUB")]
    for h in hs:
        if lex.guide[h["core"]].search(t):
            return h["core"]
    if hs:
        return hs[0]["core"]
    for k, g in lex.guide.items():
        if not k.startswith("K-PUB") and g.search(t):
            return k
    return "OTHER"


def split_objects(s, main):
    # 同一动词下可独立完成的对象分别存放。套装、渠道、同一项目同义名不自动拆开。
    if (
        has(r"\btest\w*|\bsampl\w*|\bscreen\w*", s)
        and has(r"\bsoil\b", s)
        and has(r"\bwater\b", s)
        and has(r"\b(?:and|or|both|as well as)\b", s)
    ):
        return sorted(
            [("K-R03-04", r"\bsoil\b", "do"), ("K-R03-06", r"\bwater\b", "do")],
            key=lambda p: re.search(p[1], s, re.I).start(),
        )
    if (
        has(r"\b(?:apply|applications?|register|file)\b", s)
        and has(r"\bgrants?\b", s)
        and has(r"\bloans?\b", s)
        and has(r"\b(?:or|and|both)\b", s)
        and not has(r"\b(?:fema|sba|mortgage)\b", s)
    ):
        return sorted(
            [("K-R06-07", r"\bgrants?\b", "do"), ("K-R06-04", r"\bloans?\b", "do")],
            key=lambda p: re.search(p[1], s, re.I).start(),
        )
    if (
        has(r"\bfema\b", s)
        and has(r"\bsba\b", s)
        and has(r"\b(?:apply\w*|aid|assistance|applications?|loans?)\b", s)
        and has(r"\b(?:and|or|both)\b", s)
    ):
        return sorted(
            [("K-R06-01", r"\bFEMA\b", "do"), ("K-R06-04", r"\bSBA\b", "do")],
            key=lambda p: re.search(p[1], s, re.I).start(),
        )
    if has(r"\b(?:apply|application|request|register)\w*\b", s) and has(r"\b(?:and|or|as well as)\b", s):
        # 同一申请词后的两个有名项目分别记录，不能只凭两个同义形容词拆项。
        matches = list(
            re.finditer(
                r"\b(?:[a-z]+(?:[’\x27]s)? ){0,2}(?:grants?|vouchers?|stipends?|relocation allowances?|assistance program|fee waivers?|benefits?|subsidies|loans?)\b",
                s,
                re.I,
            )
        )
        if len(matches) == 2 and has(
            r"\b(?:and|or|as well as)\b", s[matches[0].end() : matches[1].end()]
        ):
            choices = []
            for m in matches:
                phrase = re.sub(r"^(?:(?:and|or|for|the|a|an|your|their|apply|request)\s+)+", "", m[0])
                prefix = s[max(0, m.start() - 35) : m.end()]
                if has(r"\b(?:uniform|school)\b", prefix):
                    code = "K-R15-01"
                elif has(r"\b(?:child care|preschool)\b", prefix):
                    code = "K-R15-02"
                elif has(r"\b(?:rides?|bus|transit)\b", prefix):
                    code = "K-R06-10"
                elif has(r"\b(?:rental|rent)\b", prefix):
                    code = "K-R07-02"
                elif has(r"\b(?:loan|loans|sba)\b", phrase):
                    code = "K-R06-04"
                else:
                    code = "K-R06-07"
                choices.append((code, re.escape(phrase), "do"))
            if choices[0][1] != choices[1][1]:
                return choices
    if has(r"\bbottled water\b", s) and has(
        r"\b(?:not|avoid|instead of|rather than|never)\b.{0,12}\btap water\b", s
    ):
        return [("K-R03-05", r"\bbottled water\b", "do"), ("K-R03-05", r"\btap water\b", "avoid")]
    return [(main, "", "")]


def eligible_service(s):
    if not has(SERVICENOUN, s):
        return False
    return bool(has(SERVICE, s) or (access(s) and has(r"\b(?:for|at|is|are|from|to|has|on)\b", s)))


def short_context(s):
    return has(
        r"^(?:they |you |those (?:interested|eligible) |it |that |the (?:deadline|center|program) |this |applications? |eligible (?:applicants|households) |apply |register |pick (?:one|them) up|call |sign up |to apply|to register|the last day|forms? )",
        s,
    )


def advice_key(s, lex):
    if has(
        r"\b(?:were|was|had been|originally|last (?:week|year|month)|in january|on jan(?:uary)?\.? \d+)\b.{0,40}\b(?:told|urged|warned|instructed|advised|ordered|asked|encouraged|able|eligible)\b",
        s,
    ) or has(r"\bon jan(?:uary)?\.? \d+.{0,36}\b(?:told|ordered)\b", s):
        if not has(
            r"\b(?:remains? in (?:effect|force)|still (?:applies|stands|in effect)|continues? to apply|must still)\b",
            s,
        ):
            return False
    if has(
        r"^(?:applications?|registration|requests?|enrollment) (?:close[sd]?|ends?|must be received|must be submitted) (?!last|yesterday)",
        s,
    ) and not has(r"\b(?:closed|ended)\b", s):
        return True
    if has(
        r"\b(?:applications?|registration|enrollment|intake|signups?|requests?) (?:(?:for|in|to) [^.;]{1,80} )?(?:is|are) (?:now |still )?(?:open|due|being accepted)\b|\b(?:evacuation|departure) is (?:required|mandatory)\b",
        s,
    ):
        return True
    if has(
        r"\b(?:who|when|if|once|provided)\s+(?:(?:they|tenants|residents|homeowners|owners|families|survivors|renters|you|displaced people|affected families|affected residents) )?(?:apply|applies|file|submit|return|replace|call|request|reserve|enroll|register|bring|fill|sign|show|contact|seek|notify|provide|pick up|upload|send|ask|put)\w*\b",
        s,
    ):
        return True
    if has(
        r'^(?:["“\x27*•\-\s]*)(?:taking|applying|calling|visiting|filing|mailing|requesting|ordering|testing|keeping|saving|submitting|switching|using|finding|informing|contacting|entering|asking|registering|wearing|wetting|cutting|checking)\b.{2,80}\b(?:is|can be|may be|could be|will|helps?|makes?)\b.{0,45}\b(?:safer|better|important|advisable|recommended|faster|wisest|simplest|easiest|useful|effective|first step|essential|safest|protect|reduce|avoid|prevent|your best)\b',
        s,
    ):
        return True
    if has(
        r"\b(?:have|has) until [^.,!?]{1,38} to (?:apply|file|register|request|enroll|join|submit|appeal|contact|respond)\b|\b(?:safest|surest|wisest|best) (?:protection|course|choice|move|option|bet) (?:is|would be)\b|\b(?:a text|a phone call) to \d",
        s,
    ):
        return True
    if has(
        r"\b(?:have|has) \d+ (?:days|weeks|months) to\b|\b(?:is|are) (?:the |a |your )?(?:best|safer|safest|good|smart|wise|only|fastest|easiest) (?:way|bet|choice|option|step|idea)\b|\b(?:one|a) (?:call|visit|letter|request) to\b",
        s,
    ):
        return True
    if has(
        r"\b(?:could have|could not|couldn.t|would have|may have|might have|should have (?:been|already|evacuated|filed|submitted)|should not have|can no longer|was required to|used to|once could)\b",
        s,
    ):
        return False
    if has(r"\bmay\s+\d", s) and not has(SIGNAL, re.sub(r"\bmay\s+\d{1,2}", "", s)):
        return False
    if imperative(s, lex) or has(SIGNAL, s):
        return True
    return bool(
        has(r'[,:"“]\s*(?:please |always )?' + ACT + r"\b", s)
        or has(
            r"\b(?:if|when|provided)\s+(?:you|residents|renters|families|owners|tenants)\s+(?:"
            + ACT
            + r")\b|(?:^|\s)(?:to (?:get|receive|claim|use) .{3,60}, |only after you |starts? by |worth |safer than |the key is to |all you (?:need|have) to do is |(?:one )?way to .{1,40} is (?:by |to )?|can be (?:reserved|requested|claimed|booked|collected|picked up))",
            s,
        )
    )


def action_cues(s):
    return has(
        r"\b(?:"
        + ACT
        + r"|filing|applying|applications?|enrolling|requesting|taking|returning|boil|staying|stripping|wetting|photographing|using|bringing|wearing|documenting|washing|calling|checking|testing|seeking|contacting|avoid\w*|bringing|dampen|sweeping|cleaning|cover|shut|lock|obtain|discard|inspect|refrain|throw|sift|subscribe|walk away|collecting|visiting|limit|print|mail|store|fill|replace|dial|leave|return|postpone|receive|move|verify|shelter|suspend|pause|skip|reserve|reserved|track|finish|speak|show|save|consult|do|attend|enrol|wait|submit\w*|leave|replace|decline|secure|choose|hire|change|change|qualify|filed|organize|click|list|compile|drop|report)\b",
        s,
    )


def clean(s):
    # 仅做不改变原长度的转换，防止少数 Unicode 字母小写化后位置漂移。
    t = s.lower()
    if len(t) != len(s):
        t = "".join(x.lower() if len(x.lower()) == 1 else x for x in s)
    return t.replace("’", "'").replace("‑", "-").replace("–", "-")


OFFER_OBJECT = r"\b(?:(?:free|replacement|moving|storage|tire|kitchen|coat|refrigerator|mattress|cookware|health|winter|laundry|spare.room|rent deposit|travel|emergency|temporary|county|public|donated|housing|daily|rental|vehicle|mental health|family|legal|fema|sba|recovery|disaster|relief|medical|grocery|laundry|wheelchair|transportation|transit|folding|child ?care|relocation|utility|rental|financial|counseling|cleaning|food|protective|hygiene|job|interview|rent|instrument|evening|weekend|short.term|after.school|family|legal|bedding|shelter|bus|rebuilt) ){0,5}(?:coats?|school bags?|backpacks?|lodging|storage lockers?|boarding(?: for (?:pets|animals|dogs|cats))?|passes|subsid(?:y|ies)|rent supplements?|supplements?|courses?|training|coaching|tutoring|reimbursement|translation|interpretation|funds?|care|referrals?|extension|refunds?|waivers?|masks?|respirators?|n95s?|bottled water|supplies|rides?|clothing|blankets?|bedding|showers?|beds?|wheelchairs?|services?|laundry|grants?|loans?|allowances?|stipends?|assistance|aid|relief|benefits?|payments?|diapers?|furniture|counseling|appointments?|sessions?|workshops?|clinics?|kits?|tools?|housing|apartments?|shelters?|support|day ?care|child ?care|food|groceries|meals?|cards?|vouchers?|medical care|testing|tests?|medication|information|hotline|help|credits?)\b"


def offer_core(s, base):
    # 优先处理服务本体，场所不能将同段的所有服务都变成一个中心。
    if has(r"\b(?:animal|cat|dog|pet)s?\b", s) and has(
        r"\b(?:food|medicine|feed|health|boarding|care|kennel|services?|clinics?)\b", s
    ):
        return "K-R14-02"
    if has(
        r"\b(?:coaching|workforce training|training|employment counseling|interview training|job support)\b",
        s,
    ) and has(r"\b(?:workers?|unemployed|jobs?|careers?|interview|employment|laid off|workplace)\b", s):
        return "K-R06-11"
    if has(r"\b(?:school bags?|school supplies|school uniforms?|backpacks?)\b", s):
        return "K-R15-01"
    if has(r"\b(?:tuition|tutoring|school uniforms?|instruments?|lessons?)\b", s) and has(
        r"\b(?:pupils?|children|students?|schools?|education|classroom)\b", s
    ):
        return "K-R15-01"
    if has(r"\b(?:short.term lodging|housing vouchers?|emergency motel|lodging vouchers?)\b", s):
        return "K-R07-01"
    if has(
        r"\b(?:rent supplements?|room subsidy|rent subsidies|rental assistance|rental vouchers?|tenancy credit)\b",
        s,
    ):
        return "K-R07-02"
    if has(r"\b(?:masks?|respirators?|goggles?|protective (?:equipment|glasses))\b", s):
        return "K-R03-01"
    if has(r"\b(?:child ?care|day ?care|after.school care)\b", s):
        return "K-R15-02"
    if has(
        r"\b(?:medical|wheelchair|handicap|mobility aids?|prescriptions?|medications?|health screenings?)\b",
        s,
    ):
        return "K-R10-02"
    if has(r"\b(?:mental health|grief|counseling|therapy|psychological)\b", s):
        return "K-R10-01"
    if has(r"\b(?:meals?|food|grocer\w+|drinking water|bottled water)\b", s):
        return "K-R06-06"
    if has(
        r"\b(?:coats?|locks?|lockers?|storage|blankets?|cookware|laundry|showers?|bedding|beds?|blankets?|furniture|hygiene|clothing|diapers?|household goods|tools?|mattresses|storage boxes|cleaning kits?|hygiene kits?)\b",
        s,
    ):
        return "K-R06-08"
    if has(
        r"\b(?:free rides?|transit|transportation|bus passes|tire replacement|vehicle replacement|transport credit)\b",
        s,
    ):
        return "K-R06-10"
    if has(r"\b(?:rent relief|rental assistance|rent vouchers?|rent aid)\b", s):
        return "K-R07-02"
    if has(r"\b(?:temporary lodging|emergency housing|shelter beds?|temporary apartments?)\b", s):
        return "K-R07-01"
    if has(r"\b(?:legal aid|legal services?|legal clinic|legal advice)\b", s):
        return "K-R09-04"
    if has(r"\b(?:fema|federal disaster aid)\b", s):
        return "K-R06-01"
    if has(r"\b(?:grant|stipend|cash relief|payments?|allowance)\b", s):
        return "K-R06-07"
    return base


def same_named_program(prior, nxt):
    # 只认同名项目。仅“补助”“申请”等通称由独立的指代规则处理。
    z = re.match(
        r"^(?:that |the |this )(?:same )?((?:[a-z0-9-]+ ){1,4}(?:grant|voucher|benefit|plan|assistance|program|center|shelter|offer|clinic|relief|application|fund|service|credit|subsidy))\b",
        nxt,
        re.I,
    )
    return bool(
        z
        and not has(r"\b(?:new|separate|different|another|other|unrelated|prior|second)\b", z[1])
        and has(r"\b" + re.escape(z[1]) + r"\b", prior)
    )


def code_one(lex, chunk, context, limit=None):
    # A 明确动作，S 带入口服务，R0 仅有资源，P 公众，X 排除，U 未决。
    a, b = chunk
    body = context["text"]
    original = body[a:b]
    s = clean(original)
    si = context["si"]
    prev = context["prev"]
    nxt = context["next"]
    p = clean(prev)
    n = clean(nxt)
    support = []
    cross = 0
    hits, rejects = lex.match(s, limit)
    events = lex.event_matches(original)
    # 留痕写法只出现在检索记录，不进入任何裁决、动作规范化或步骤键。
    trace_hits = hits
    hits = [h for h in trace_hits if h["route"] != "trace_only"]
    hit_ids = list(dict.fromkeys(h["pid"] for h in trace_hits))
    local = has(LOCAL, s)
    affected = has(AUD, s)
    incident = context["incident"]
    scope = incident and (local or not has(OTHER, s))
    ref = ""
    objcontext = ""
    # 只给指代明确的紧邻上一句补对象，记录文字和坐标，歧义不做无条件补全。
    if (
        prev
        and short_context(s)
        and not has(OTHER, p)
        and not has(CLOSED, p)
        and has(
            r"\b(?:grant|benefits?|assistance|program|aid|loan|form|kit|permit|application|masks?|vouchers?|payments?|center|clinic|fund|workshop|meal|shelter)\b",
            p,
        )
    ):
        if has(
            r"\b(?:apply|register|file|pick (?:them|one) up|sign up|submit|request|enroll|collect|visit|call|send it|apply for it|open|accept\w*|applications? (?:close|end|are due|must be received|must be submitted))\b",
            s,
        ) and not has(
            r"\b(?:fema|sba|insur\w*|grants?|loans?|permits?|assistance|contractors?|tax|debris|shelter|help|school|masks?)\b",
            s,
        ):
            if has(
                r"\b(?:grant|loan|aid|fund|program)\b.{0,20}\b(?:and|or)\b.{0,28}\b(?:grant|loan|aid|fund|program)\b",
                p,
            ):
                ref = "ambiguous"
            else:
                objcontext = p
                ref = "prior"
                support.append(context["prev_span"])
                cross = 1
    if (
        prev
        and not ref
        and has(
            r"\b(?:complete|fill out|sign|read|review|send|return|submit|answer|check|file|flag|upload) (?:it|one|this|them|the form)\b",
            s,
        )
        and has(
            r"\b(?:surveys?|questionnaires?|applications?|slips?|documents?|agreements?|forms?|waivers?|passes?|vouchers?|reports?|contracts?)\b",
            p,
        )
    ):
        if has(
            r"\b(?:two|several|multiple|three|four|various|both)\b.{0,26}\b(?:forms?|documents?|agreements?|applications?|surveys?)\b",
            p,
        ):
            ref = "ambiguous"
        elif not has(CLOSED, p) and not has(OTHER, p):
            ref = "prior"
            objcontext = p
            support.append(context["prev_span"])
            cross = 1
    pub = flags(s)
    if (
        pub == "K-PUB3-01"
        and has(r"\b(?:at|in|outside|inside|behind|near|from)\s+(?:the |a )?(?:town|city) hall\b", s)
        and has(
            r"\b(?:free|pickup|service|distribut\w*|available|pick up|collect|request|drop in|open|provided)\b",
            s,
        )
        and not has(
            r"\b(?:attend|debate|hearing|public comment|speak at|rally|council meeting|petition)\b", s
        )
    ):
        pub = ""
    if has(
        r"\b(?:invite|urge|ask|tell|advise|encourage|remind|warn)(?:s|d)? (?:donors?|contributors?|the public|readers?|volunteers?) (?:not )?to\b",
        s,
    ) and has(r"\b(?:give|send|contribute|donate|bring|drop off|buy|pledge)\b", s):
        pub = "K-PUB1-01"
    if has(
        r"\b(?:pledge|donate|contribute|send|give|bring|drop off)\b.{0,48}\b(?:money|supplies|bedding|mattresses|sheets|food|vouchers|cash|clothes|gift cards|blankets)\b",
        s,
    ) and has(
        r"\b(?:donors?|supporters?|readers?|donations?|give|fundraiser|pledge|contribute|drop off)\b", s
    ):
        pub = "K-PUB1-01"
    if has(
        r"\b(?:found|picked up|come across|sees?) (?:a |an |the )?(?:lost |stray )?(?:animal|dog|pet|cat)\b",
        s,
    ) and not has(r"\b(?:your|their|own) (?:lost )?(?:cat|dog|pet)\b", s):
        pub = "K-PUB2-01"
    if (
        has(
            r"\b(?:attend|join|participate in|speak at)\b.{0,38}\b(?:meeting|session|debate|hearing|forum)\b",
            s,
        )
        and has(
            r"\b(?:debate|county budget|city budget|rezone|zoning|public comment|county policy|council decision|town hall)\b",
            s,
        )
        and not has(r"\b(?:their own|help with|for help)\b", s)
    ):
        pub = "K-PUB3-01"
    if has(r"\b(?:survey|questionnaire)\b", s) and has(
        r"\b(?:matched|match|connect|referral|housing help|placement)\b", s
    ):
        pub = ""
    if pub == "K-PUB1-01" and has(
        r"\b(?:send|bring|mail|return|submit)\b.{0,42}\b(?:extension|authorization|identification|identity|membership|claim|registration|entry|access|renewal|request)\s+(?:cards?|forms?|slips?)\b",
        s,
    ):
        pub = ""
    if has(
        r"\b(?:help wanted|volunteers? (?:needed|wanted)|seeking volunteers?|volunteers? may|volunteers? (?:are )?(?:invited|asked)|seeking helpers)\b",
        s,
    ):
        pub = "K-PUB2-01"
    if has(r"\b(?:attend|testify|speak)\b.{0,42}\b(?:discuss|debate|comment on|vote on)\b", s):
        pub = "K-PUB3-01"
    if has(r"\b(?:give|do not give|drop off|bring|donate|contribute|send)\b", s) and has(
        r"\b(?:donation requests?|donation drives?|contribut\w*|donations? (?:needed|wanted|welcome)|wish list|give today)\b",
        context["prior2"],
    ):
        if not has(
            r"\b(?:application|insurance|claim|documents?|forms?|photos?|evidence|bills?|receipts?|birth certificates?|ids?|entry|payment|permits?)\b",
            s,
        ):
            pub = "K-PUB1-01"
    if pub == "K-PUB2-01" and has(
        r"\b(?:sign up for|request|schedule|seek|requesting|get|ask for|receive|need|apply for|reserve)\b.{0,30}\bvolunteers?\b.{0,47}\b(?:cleanup|crew\w*|debris|sift\w*|clean|ash|help|assistance|clear)\b",
        s,
    ):
        pub = ""
    if pub == "K-PUB2-01" and has(
        r"\b(?:request|need|ask for|homeowners can get|requesting|requests for) .{0,24}volunteer (?:cleanup|crew|help|assistance)",
        s,
    ):
        pub = ""
    if pub == "K-PUB3-01" and has(
        r"\b(?:their|your|his|her) (?:own )?(?:claims?|applications?|permits?)\b", s
    ):
        pub = ""
    agency = actor_agency(s)
    base = s + (" " + objcontext if objcontext else "")
    k = pub or choose_core(base, hits, lex)
    if events and not pub:
        leading = events[0]
        detail = next(
            (
                ev
                for ev in events
                if ev["core"] == "K-R05-06"
                and ev["object"] in ("inventory waiver", "insurance extension", "insurance reinspection")
            ),
            None,
        )
        if detail:
            events.remove(detail)
            events.insert(0, detail)
            leading = detail
        if not (
            k
            in (
                "K-R06-02",
                "K-R06-03",
                "K-R04-04",
                "K-R02-02",
                "K-R03-01",
                "K-R15-02",
                "K-R03-05",
                "K-R04-02",
                "K-R05-05",
                "K-R09-01",
                "K-R09-03",
                "K-R13-01",
                "K-R06-05",
                "K-R06-10",
                "K-R01-07",
                "K-R06-04",
            )
            and leading["core"]
            in ("K-R06-01", "K-R05-03", "K-R05-01", "K-R06-07", "K-R08-04", "K-R03-10", "K-R01-01")
        ):
            k = leading["core"]
    if (
        not pub
        and has(
            r"\b(?:home la (?:program|money|incentives?)|heat pump rebates?|all.electric incentives?|electrification rebates?)\b",
            s,
        )
        and has(r"\b(?:rebuild\w*|homeowners?|reconstruction|after .{0,30}fire)\b", s)
    ):
        k = "K-R08-08"
    data = details(original)
    direction = (
        "avoid"
        if has(
            r"\b(?:not to donate|not to send|not to contribute|not to bring|must not|should not|shouldn't|may not|do not|don't|never|avoid|stay (?:away|off|out)|refrain|stop using|keep away|steer clear|hold off|no more|mustn.t|skip|stop bringing|keep .{0,24}away from)\b",
            s,
        )
        else "do"
    )
    if has(
        r"\b(?:do not|don't|must not|mustn't|should not|shouldn't|never) (?:forget|wait|delay|hesitate|skip|neglect|put off)\b",
        s,
    ):
        direction = "do"
    signal = advice_key(s, lex)
    if events and has(
        r"\b(?:should|can|may|must|need to|have to|ought to|are to) be (?:thrown out|thrown away|replaced|discarded|disposed of|tossed|requested|submitted|reported|filed|claimed)\b",
        s,
    ):
        signal = True
    if events and has(
        r"\b(?:if|when|provided|once|who|after) (?:eligible |returning |the |affected )?(?:tenants?|displaced (?:owners|residents|tenants)|households?|families|owners?|renters?|residents?|applicants?|parents?|people|survivors?|they|you)\b.{0,18}\b(?:"
        + ACT
        + r")\b",
        s,
    ):
        signal = True
        agency = False
    if (
        events
        and has(r'^[\s"“‘*•\-\d.):]*(?:and |also |then |first |next |please )?(?:' + ACT + r")\b", s)
        and not agency
    ):
        signal = True
    if events and has(
        r"\b(?:recommend|advise|suggest|encourage|urge)(?:d|s)? (?:that |all )?(?:you |residents? |owners? )?\w+ing\b",
        s,
    ):
        signal = True
    offered = eligible_service(s) or bool(
        has(SERVICENOUN, s)
        and data["access"]
        and has(r"\b(?:for|to|until|through|from|at|can|open|available|free)\b", s)
    )
    access_data = data["access"].copy()
    # 完全独立的服务句不因整篇提到受灾家庭就自动取得受众。
    beneficiary = (
        affected
        or has(
            r"\b(?:renters?|families|residents?|homeowners?|owners?|tenants?|parents?|evacuees?|victims?)\b",
            s,
        )
        and (local or incident)
    )
    if (
        not beneficiary
        and offered
        and incident
        and has(
            r"\b(?:workers?|children|students?|people|pupils?|employees?|families|tenants?|customers?|commuters?|applicants?|seniors?|patients?)\b.{0,47}\b(?:lost|burned|burnt|displaced|evacuated|forced to|laid off|evicted|relocated|whose (?:homes|jobs|schools|buildings|lives|vehicles)|driven from|fire victims)\b",
            s,
        )
    ):
        beneficiary = True
    if offered and not beneficiary and context["list_scope"]:
        u, v = context["list_scope"]
        if has(AUD, body[u:v]) and not has(OTHER, body[u:v]):
            beneficiary = True
            support.append([u, v])
            cross = 1
    if not beneficiary and a > context["sentence_begin"] and offered:
        lead = body[context["sentence_begin"] : a]
        if (
            has(r"^\s*(?:for|to|among) .{0,90},", lead)
            and has(AUD, lead)
            and not has(OTHER, lead)
            and not has(r"\b(?:new group|another group|other residents|unaffected|instead)\b", s)
        ):
            beneficiary = True
            support.append([context["sentence_begin"], context["sentence_begin"] + lead.index(",")])
    scope_bad = has(OTHER, s) and not local
    safe_safety = has(
        r"\b(?:safe\w*|burn\w*|ash|debris|protect\w*|smok\w*|flood\w*|warn\w*|hazard\w*|toxic\w*|water|appliances?|life|fraud|scam\w*|insur\w*|claims?|contractor\w*|account|mortgage|pilot light|woodpiles?|wood fence|safety|red tag|fees?|pay|losses|sell|building|ash|washes|flood|cash|damage\w*|loss|identity|payment|money|harm|permit fees?|filter|ocean|wires?|gas|power|danger\w*|risks?|child\w*|cost|poison\w*|health|testing|electri\w*|dust)\b",
        s,
    )
    qview = re.sub(r'^[\s"“‘]*(?:(?:q|question)[.:]\s*)?', "", s).strip('”"\x27 ')
    nview = re.sub(r'^[\s"“‘]*(?:(?:a|answer)[.:]\s*)?', "", n)
    question = bool(
        qview.endswith("?")
        and has(
            r"^(?:should|can|may|do|is|what|where|which|must|when|how|could|will|are|would|why|does|has|have)\b",
            qview,
        )
    )
    resolved = question and bool(re.match(r"^(yes|no)(?:[.,!]|$)", nview))
    if resolved:
        direction = "avoid" if nview.startswith("no") else "do"
        if nview.startswith("no") and has(
            r"\b(?:apply|file|submit|request|receive|claim|appeal|enroll|register|qualify)\b", s
        ):
            signal = False
        if nview.startswith("yes"):
            tail = details(nxt)
            if tail["time"]:
                data["time"] = tail["time"]
                data["deadline"] = tail["deadline"]
            data["access"].update(tail["access"])
            access_data = data["access"].copy()
        signal = True
        support.append(context["next_span"])
        cross = 1
        if k == "OTHER" and has(r"\bsmok\w*", s):
            k = "K-R03-03"
    complement = has(
        r"(?:apply for|submit|request|appeal|file|contact|call|seek|register for|sign up|pick up|visit|bring|enroll|collect|obtain|ask|reserve)\b",
        s,
    )
    extra_condition = extract(
        r"\b(?:if|unless|provided that|only when|only after|as long as|before you|when you|until (?:it is|officials))\b[^,.;!?]{1,135}",
        original,
    )
    # 条件、方向和可选行动可能同句并存，先处理已明确的撤回/失效。
    trace = {
        "span": [a, b],
        "sentence": si,
        "matching": hit_ids,
        "blocked": sorted(set((h["pid"], h["blocked"]) for h in rejects)),
        "links": list(
            dict.fromkeys(
                (h["pid"], h["start"] + a, h["end"] + a, h["obj_start"] + a, h["obj_end"] + a, h["gap"])
                for h in trace_hits
            )
        ),
        "events": [
            (
                ev["frame_id"],
                ev["core"],
                ev["verb_span"][0] + a,
                ev["verb_span"][1] + a,
                ev["object_span"][0] + a,
                ev["object_span"][1] + a,
            )
            for ev in events
        ],
        "cue": k,
        "audience": bool(beneficiary),
        "cue_action": signal,
        "event_in_text": incident,
    }

    def out(status, kind, rule, why, actor="resident", core=None, addr="", rx="", direct=""):
        label = core or k
        coredata = lex.core.get(label, {})
        d = direct or direction
        h = [x for x in hits if x["core"] == label]
        off1, off2 = anchor_item(original, label, rx, lex, h)
        act = coredata.get("act", "")
        ob = coredata.get("object", "")
        if h and not rx and not h[0]["nominal"]:
            actual = h[0]["verb"].lower()
            # 行动的标准化不将不同动作仅因共享一个主题就折叠。
            if actual.split(" ")[0] in {
                "appeal",
                "check",
                "verify",
                "submit",
                "ask",
                "apply",
                "file",
                "request",
                "test",
                "call",
                "report",
                "document",
                "replace",
                "evacuate",
                "avoid",
                "wash",
                "enroll",
                "pick",
                "return",
                "turn",
                "donate",
                "pay",
                "visit",
                "attend",
                "contact",
                "show",
                "send",
            }:
                act = actual.split(" ")[0]
        if label == "K-R05-01" and act in ("file", "submit", "report", "open"):
            act = "file"
        if label == "K-R03-05" and rx:
            ob = "tap water" if d == "avoid" else "bottled water"
        if label == "K-R01-01" and has(r"\b(?:ready|prepared|prepare)\b", s):
            act = "prepare to evacuate"
        if label == "K-R09-03" and has(r"\b(?:postpone|defer|delay)\b", s):
            act = "defer"
        if label == "K-R06-04" and has(r"\bsba\b", s):
            ob = "SBA loan"
        if label == "K-R05-01" and has(r"\b(?:cars?|auto|vehicles?|automobiles?)\b", s):
            ob = "auto insurance claim"
        if label == "K-R04-03" and has(r"\bhotline\b", s):
            act = "contact"
        if kind == "S":
            act = "access"
        if kind == "S" and not ob:
            ob = extract(SERVICENOUN, s)
        if (
            label == "K-R03-01"
            and kind == "A"
            and has(r"\b(?:pick (?:them |it )?up|collect|obtain|pick up|collected|picked up)\b", s)
        ):
            act = "collect"
        if label == "K-R03-02" and has(r"\b(?:leaf blower|leaf blowers)\b", s):
            act = "use"
            ob = "leaf blower"
        if label == "K-R03-05" and not rx and has(r"\b(?:tap water|bottled water|drinking water)\b", s):
            ob = extract(r"\b(?:tap water|bottled water|drinking water)\b", s)
            if has(r"\b(?:drink|boil|cook)\b", s):
                act = extract(r"\b(?:drink|boil|cook)\b", s)
        if (
            label == "K-R06-03"
            and has(r"\b(?:check|track|ask about|ask .{0,19}about|update)\b", s)
            and not has(r"\bappeal\b", s)
        ):
            act = "update" if has(r"\bupdate (?:your|their)\b", s) else "check"
            ob = "FEMA application"
        if label == "K-R06-07" and not has(r"\bgrant\w*", base) and kind == "A":
            ob = "disaster assistance"
        if label == "K-R04-04" and has(r"\b(?:sign up|schedule|arrange|get|request|ask for)\b", s):
            act = "request"
        if act == "pick":
            act = "collect"
        if (not act or not ob) and status == "Yes":
            status, kind, rule, why = "Check", "U", "U5", "尚无可核动宾"
        if status in ("Yes", "Check") and kind in ("A", "S") and not scope:
            status, kind, rule, why = "Check", "U", "U4", "需核实与目标火灾的联系"
        ids = sorted(set(x["pid"] for x in h))
        # 有具体服务入口的案件，保留入口地址与英文中的原始表达。
        strength = (
            "must"
            if has(r"\b(?:must|required|mandatory|ordered to|shall)\b", s)
            else (
                "can"
                if kind == "S" or has(r"\b(?:can|may|eligible|permitted|welcome to)\b", s)
                else "should"
            )
        )
        instance = extract(
            r"\b(?:FEMA|SBA|IRS|CalFresh|CalWORKs|Edison|Red Cross|LAFLA|USPS|Right.of.Entry|ROE|Pasadena Humane)\b",
            base,
        )
        if rx and label in ("K-R06-01", "K-R06-04") and has(r"\b(?:fema|sba)\b", s):
            instance = "FEMA" if label == "K-R06-01" else "SBA"
        if has(r"\b(?:mask|glove|respirator|goggle)\w*", s) and label == "K-R03-01":
            ob = (
                " + ".join(
                    sorted(
                        set(
                            x.rstrip("s")
                            for x in re.findall(r"\b(?:mask|glove|respirator|goggle)s?\b", s)
                        )
                    )
                )
                or ob
            )
        if label == "K-R07-03" and has(r"\b(?:when|if) tenants? ask\b", s):
            act = "request"
            ob = "tenancy remedy"
        if not addr:
            addr = "group" if data["who"] else "reader"
        event = next((z for z in events if z["core"] == label), None)
        rawverb = rawobj = ""
        vspan = ospan = None
        frame = ""
        if event and not rx and kind in ("A", "U"):
            vu, vv = event["verb_span"]
            ou, ov = event["object_span"]
            vspan = [a + vu, a + vv]
            ospan = [a + ou, a + ov]
            rawverb = original[vu:vv]
            rawobj = original[ou:ov]
            frame = event["frame_id"]
            off1, off2 = min(vu, ou), max(vv, ov)
            act = event["act"]
            if label not in {"K-R03-01", "K-R03-05", "K-R06-04"}:
                ob = event["object"]
            observed = plain(rawobj)
            if label in (
                "K-R05-01",
                "K-R11-01",
                "K-R11-03",
                "K-R06-07",
                "K-R06-08",
                "K-R06-10",
                "K-R15-01",
                "K-R10-02",
                "K-R09-01",
                "K-R09-05",
                "K-R07-03",
                "K-R05-02",
                "K-R04-01",
                "K-R13-02",
                "K-R02-04",
                "K-R01-03",
                "K-R01-04",
                "K-R03-10",
                "K-R06-05",
                "K-R09-02",
                "K-R08-01",
            ):
                if not instance or instance.casefold() not in observed:
                    instance = " / ".join(t for t in (instance, observed) if t)
            if has(r"\b(?:photograph|take pictures of|take photos of)\b", rawverb):
                act = "photograph"
            if has(
                r"\b(?:sign|withdraw|flag|read|review|reopen|monitor|correct|display|verify|dispute|check|reserve)\b",
                rawverb,
            ):
                act = plain(rawverb)
            if label == "K-R03-10" and has(r"\baway from\b", s):
                d = "avoid"
            if label == "K-R05-01" and has(r"\b(?:cars?|auto|vehicles?)\b", s):
                ob = "auto insurance claim"
        elif rx:
            rawobj = original[off1:off2]
            ospan = [a + off1, a + off2]
            v = re.search(
                r"\b(?:tests?|test\w*|sampl\w*|apply|file|applications?|use|drink|submit|register|request|wear|seek|obtain)\b",
                original,
                re.I,
            )
            if v:
                rawverb = v[0]
                vspan = [a + v.start(), a + v.end()]
            if has(
                r"\b(?:grants?|loans?|stipends?|benefits?|allowances?|waivers?|vouchers?|subsidies)\b",
                rawobj,
            ):
                instance = rawobj.casefold()
                act = "apply"
                ob = rawobj.casefold()
        elif kind in ("S", "R0"):
            # 服务不能虚构“申请”一词。保留文本中的服务名和对应的接入线索。
            candidates = [
                f
                for f in re.finditer(OFFER_OBJECT, original, re.I)
                if not has(
                    r"^\s+(?:column|essay|section|article|press release|story|office budget|history|fundraiser|portal|bulletin|website|report|circular|project history|announcement)\b",
                    original[f.end() : f.end() + 28],
                )
            ]
            t = max(candidates, key=lambda m: (len(m[0].split()), -m.start())) if candidates else None
            if t:
                off1, off2 = t.span()
                ospan = [a + off1, a + off2]
                rawobj = t[0]
                ob = plain(t[0])
                if kind == "S":
                    act = "access"
            if kind == "R0":
                act = ""
        elif kind in ("A", "P", "U") and h:
            z = next((item for item in h if item["route"] != "trace_only"), None)
            if z:
                u, v = z["start"], z["end"]
                x, y = z["obj_start"], z["obj_end"]
                vspan = [a + u, a + v]
                ospan = [a + x, a + y]
                rawverb = original[u:v]
                rawobj = original[x:y]
        if (
            label == "K-R06-01"
            and kind == "A"
            and has(r"\b(?:helpline|hotline|help line|disaster assistance line)\b", s)
            and not has(r"\b(?:apply|register|submit|file)\b", s)
        ):
            act = "contact"
            ob = "FEMA helpline"
        if kind in ("A", "S") and not rawobj and (off2 - off1) < max(1, len(original.rstrip('.!?,”"'))):
            rawobj = original[off1:off2]
            ospan = [a + off1, a + off2]
        if (
            kind == "A"
            and (
                has(r"\b(?:applications?|registration|requests?)\b", s)
                and has(r"\b(?:due|deadline|close|accepted|open|end|must be received)\b", s)
            )
            and not rawverb
        ):
            nm = re.search(r"\b(?:applications?|registration|requests?)\b", original, re.I)
            rawverb = nm[0]
            vspan = [a + nm.start(), a + nm.end()]
            act = {"registration": "register", "application": "apply", "request": "request"}[
                plain(rawverb).rstrip("s")
            ]
            g = re.search(OFFER_OBJECT, original, re.I)
            if g:
                rawobj = g[0]
                ospan = [a + g.start(), a + g.end()]
                instance = plain(rawobj)
                off1 = min(g.start(), nm.start())
                off2 = max(g.end(), nm.end())
        if (
            kind == "A"
            and label == "K-R03-01"
            and has(r"\b(?:safety|protective) (?:glasses|goggles)\b", s)
            and "glasses" not in ob
        ):
            ob += " + protective glasses"
        if kind == "A" and label == "K-R03-09" and event and event["act"] == "eat" and d != "avoid":
            status, kind, rule, why = "Check", "U", "U6", "核对食用与禁止食用的方向"
        if kind == "A" and label == "K-R07-03" and has(r"\b(?:when|if) tenants? ask\b", s):
            act = "request"
            ob = "tenancy remedy"
        if kind == "A" and label == "K-R04-03" and has(r"\bhotline\b", s):
            act = "contact"
            ob = "debris hotline"
        if kind == "A" and label == "K-R01-01" and has(r"\b(?:ready|prepared|prepare)\b", s):
            act = "prepare to evacuate"
        if (
            kind == "A"
            and label == "K-R03-01"
            and has(r"\b(?:pick (?:them |it )?up|collect|obtain|pick up|collected|picked up)\b", s)
        ):
            act = "collect"
        if kind == "A" and label == "K-R03-09" and event and event["act"] == "eat" and d != "avoid":
            status, kind, rule, why = "Check", "U", "U6", "核对食用与禁止食用的方向"
        if kind == "A" and label == "K-R07-03" and has(r"\b(?:when|if) tenants? ask\b", s):
            cmd = re.search(r"\bask(?: in writing)?\b", original, re.I)
            if cmd:
                rawverb = cmd[0]
                vspan = [a + cmd.start(), a + cmd.end()]
                off1, off2 = cmd.span()
                target = re.search(
                    r"\b(?:clean|repair|remedy|correct)\s+.{1,30}?(?:units?|apartments?|premises|conditions?)\b",
                    original,
                    re.I,
                )
                if target:
                    rawobj = target[0]
                    ospan = [a + target.start(), a + target.end()]
        if (
            kind == "A"
            and label in ("K-R03-04", "K-R03-06")
            and has(
                r"\b(?:ask|call|contact|request)\b.{0,58}\b(?:county|city|department|officials?|provider|lab|company)\b.{0,20}\b(?:to|for)\b.{0,12}\b(?:test|check|analyze|inspect|sample|screen)",
                s,
            )
        ):
            act = "request"
            ob = "soil testing" if label.endswith("04") else "water testing"
            vm = re.search(r"\b(?:ask|call|contact|request)\b", original, re.I)
            if vm:
                rawverb = vm[0]
                vspan = [a + vm.start(), a + vm.end()]
                off1 = min(off1, vm.start())
        if kind in ("A", "S") and (not act or not ob):
            raise ValueError("肯定项缺失规范动宾")
        eid = [list(q) for q in support if q]
        return dict(
            status=status,
            kind=kind,
            rule=rule,
            reason=why,
            core_id=label,
            type=coredata.get("type", "OTHER"),
            pattern_ids=ids,
            start=a + off1,
            end=a + off2,
            anchor=original[off1:off2],
            quote=original,
            clause_span=[a, b],
            support=eid,
            actor=actor,
            act=act,
            object=ob,
            direction=d,
            instance=instance,
            condition=extra_condition,
            surface_act=rawverb,
            surface_object=rawobj,
            verb_span=vspan,
            object_span=ospan,
            frame=frame,
            strength=strength,
            address=addr,
            cross_sentence=cross,
            indirect=int(kind == "S" or bool(extra_condition) or (h and h[0]["nominal"] or 0)),
            pattern_route=sorted({v["route"] for v in h}),
            **data,
        )

    def result(st, kind, r, why, actor="resident", addr=""):
        return [out(st, kind, r, why, actor=actor, addr=addr)], trace

    def exclude(rule, why, actor="excluded"):
        return result("No", "X", rule, why, actor)

    if (
        has(
            r"\b(?:newspaper|our newsroom|your photos to us|photos for (?:the )?(?:coverage|paper)|newspaper.s|the photo desk|photo editor|editors?|our coverage|reporters?)\b",
            s,
        )
        and has(r"\b(?:send|submit|show|share|forward|contact|write|email|tell)\b", s)
        and not has(r"\b(?:said|told|reported|announced|advised|asked by)\b", s)
    ):
        return exclude("4e", "媒体邀稿或投稿请求")
    if offered and has(
        r"\b(?:unaffected|non.affected|not (?:directly )?(?:displaced|affected|impacted)|not (?:fire|wildfire) (?:victims|survivors)|outside the affected area|without fire losses|no damage from the fires?|unconnected with the fire)\b",
        s,
    ):
        if has(
            r"\b(?:both|including|as well as|and (?:also )?(?:affected|displaced)|affected and)\b", s
        ):
            return result("Check", "U", "U.audience", "混合受众，需要确认受灾者可以使用")
        return exclude("2a.unaffected", "明确指向未受灾人群")
    # 确认宾语从句里的执行者。被要求采取行为的公共部门不等于信息的发出者。
    org = r"(?:(?:the |a |an )?(?:(?:[a-z-]+ ){0,4})?(?:departments?|officials?|staff(?: members?)?|agencies|agency|authorities|inspectors?|contractors?|landlords?|banks?|businesses|insurers?|utilities|employers?|companies|associations?|nonprofits?|firefighters?|county|district|government|council|city|crews?|red cross|fema|epa))"
    addressee = has(
        r"\b(?:asked|urged|urges|presses|pressed|calls? on|called on|demanded|tells?|told|advised|encouraged|ordered|reminded|directed|requested)\b (?:that )?"
        + org
        + r" (?:to|should|must|can|need to|will)\b",
        s,
    )
    top_org = has(
        r"^(?:the |a |an )?(?:[a-z-]+ ){0,3}(?:department|association|division|officials?|agency|staff|crews?|firms?|insurers?|landlords?|nonprofits?|employers?|corporations?|council|commission|office|school board|authorities|auditors?|adjusters?|managers?|employees?|administrators?|vendors?|operators?|responders?) (?:must|should|can|shall|may|need to|will)\b",
        s,
    )
    own_request = has(
        PEOPLE
        + r".{0,40}\b(?:can|may|must|should|need to|are advised to) (?:ask|contact|call|tell|request)\b",
        s,
    )
    conditional_request = has(
        r"\b(?:if|when|once|after|provided) (?:tenants?|renters?|you|applicants?|owners?|residents?|families|they|workers?|borrowers?|homeowners?|survivors?)\s+(?:apply|submit|request|ask|contact|file|mail|register|write|notify|provide|call|bring|appeal|sign)\b",
        s,
    )
    if (
        (addressee or top_org)
        and not conditional_request
        and not own_request
        and not has(
            r"\b(?:residents?|renters?|homeowners?|you|families|households?|survivors?) (?:can|should|must|may|need to|are asked to|are required to)\b",
            s,
        )
        and not (
            offered
            and beneficiary
            and access_data
            and has(r"\b(?:available|open to|for residents|distribut\w*|provid\w*|offer\w*)\b", s)
        )
    ):
        return exclude("2e.target", "行动由机构执行，不能把建议来源当作执行者", "business_or_official")
    if (signal or offered) and context["next_block"] and not nxt:
        q, r = context["next_block"]
        other = clean(body[q:r])
        shared = (
            set(plain(s).split())
            & set(plain(other).split())
            & set(
                "grant voucher benefit plan assistance program center shelter offer clinic relief application fund service credit subsidy order restriction advisory requirement warning".split()
            )
        )
        if (
            shared
            and (
                same_named_program(s, other)
                or has(
                    r"^(?:that |the |this |its )?(?:same )?(?:grant|voucher|benefit|plan|assistance|program|center|shelter|offer|clinic|relief|application|fund|service|credit|subsidy|order|restriction|advisory|requirement|warning)\b",
                    other,
                )
            )
            and not has(r"\b(?:not|never|hasn't|hadn't|isn't|wasn't|has not|had not)\b", other)
            and has(
                r"\b(?:expired|ended|passed|filled|closed|rescinded|withdrawn|lifted|canceled|cancelled|full|exhausted|discontinued|terminated)\b",
                other,
            )
        ):
            cross = 1
            support.append([q, r])
            if has(r"\b(?:new|another|still|extension|reopen\w*|already|separate|other)\b", other):
                return result("Check", "U", "U3", "跨段状态变化，需判断对象和时间")
            return exclude("1f.block", "下一段开头明确撤回或关闭同名事项")
    if (
        offered
        and not signal
        and has(
            r"\b(?:essay|opinion piece|history|background information|retrospective|photographs?|archive of|stories about|explainer)\b",
            s,
        )
        and not has(
            r"\b(?:how to (?:receive|apply|register)|can be collected|available (?:by|from|at|to)|apply by|are due)\b",
            s,
        )
    ):
        return exclude("3d.background", "该网站只介绍背景，没有给服务入口")
    if (
        prev
        and offered
        and has(
            r"^(?:the |that )?(?:sole access route|only (?:way|portal|access|contact)|access route|application portal|contact for (?:this|that)|cutoff for (?:this|that)|deadline for (?:this|that)|closing date for (?:this|that))\b",
            s,
        )
        and eligible_service(p)
        and not has(r"\b(?:another|separate|different|other)\b", s)
        and not signal
    ):
        return exclude("3d.support", "为上一条服务补充入口，不增记步骤")
    if (
        (signal or offered)
        and has(
            r"\b(?:one of (?:these|the) (?:two|several) groups|one of (?:two|several) groups|only one of the projects|either group|either program|one of them)\b",
            s,
        )
        and has(
            r"\b(?:not (?:identify|say|name|specify|indicate)|unspecified|unknown which|unclear|not clear)\b",
            n + " " + s,
        )
    ):
        if nxt:
            support.append(context["next_span"])
            cross = 1
        return result("Check", "U", "U4", "有多个受益群体或项目，指代未确定")
    if offered and has(
        r"\b(?:no (?:resident |further |individual )?(?:action|application|contact|steps?) (?:is |are )?(?:needed|required|necessary)|nothing (?:residents|families|people|you) (?:need|have) to do|credited automatically|will receive it automatically|automatically (?:to|for|credited|applied|enrolled|assigned|issued)|automatically (?:add|issue|pay|send|credit))\b",
        s,
    ):
        return exclude("3d.auto", "自动到账或免办，无需居民行动")
    if (
        offered
        and has(
            r"\b(?:no (?:resident |further |household )?(?:action|application|request|steps?) (?:is |are )?(?:needed|required|necessary)|no (?:one|resident) (?:has|needs) to apply|credited automatically|households need do nothing)\b",
            n,
        )
        and not has(r"\b(?:another|separate|different|unrelated)\b", n)
    ):
        support.append(context["next_span"])
        cross = 1
        return exclude("3d.auto", "相邻句表明自动办理")
    if offered and (
        has(
            r"\b(?:still awaiting approval|yet to be approved|pending board approval|would be available|has not been approved|has yet to open|nothing has been approved)\b",
            s,
        )
        or has(r"\b(?:approval |authorization )?is (?:still )?pending\b", s)
    ):
        return exclude("1f.proposed", "计划尚未获批或仍属假设")
    if (
        offered
        and has(
            r"\b(?:came from|were shipped from|originated at|were donated by|came out of|were funded (?:by|from))\b",
            s,
        )
        and not has(r"\b(?:pick up|available|provision|apply|collect|get|can|until|through)\b", s)
    ):
        return exclude("3d.source", "仅为物资来源，没有领取信息")
    if (
        (offered or signal)
        and has(
            r"\b(?:flood|earthquake|hurricane|tornado|landslide|storm|typhoon|cyclone) (?:evacuees?|victims?|survivors?|refugees?|families|residents?|households?)\b",
            s,
        )
        and not has(r"\b(?:burn (?:area|scar)|eaton|palisades|debris flow|wildfire|this fire)\b", s)
    ):
        return exclude("4a", "该服务明确提供给其他事件的受灾者")
    if (
        (signal or offered)
        and has(
            r"\b(?:closed to (?:the )?public|no (?:more )?(?:beds?|places?|rooms?|kits?|appointments?|spaces?|slots?|supplies) (?:are )?(?:left|remain|available)|(?:all|the last) (?:available )?(?:places|rooms|supplies|appointments|beds|slots|spaces|kits) (?:are |have been )?(?:now |already )?(?:taken|claimed|booked|filled|exhausted|gone|allocated|reserved)|sold out|no (?:more )?(?:requests?|applications?) (?:are |will be )?accepted)\b",
            n,
        )
        and not has(r"\b(?:different|other|another|separate|unrelated|except|reopened|additional)\b", n)
    ):
        support.append(context["next_span"])
        cross = 1
        return exclude("1f.capacity", "明示已无名额、无库存或不对公众开放")
    if (
        (signal or offered)
        and has(
            r"\b(?:correction|clarification|updated notice|update|corrected|revised notice|subsequent notice|later notice)\b",
            n,
        )
        and has(r"\b(?:closed|ended|expired|canceled|cancelled|sold out|withdrawn|full|no longer)\b", n)
    ):
        support.append(context["next_span"])
        cross = 1
        shared = (
            set(plain(s).split())
            & set(plain(n).split())
            & set(
                "grant credit subsidy fund benefit voucher program appointment shelter masks supplies distribution service aid applications meal allowance center office program".split()
            )
        )
        forbidden = extract(r"\bnot (?:the |this |that |an? )?[^,.;]{1,50}(?=,|\.|;|$)", n)
        protected = bool(
            forbidden
            and (shared & set(plain(forbidden).split()))
            and not has(r"\b(?:not (?:yet )?(?:available|open|active)|no longer)\b", forbidden)
        )
        if protected:
            support.pop()
            cross = int(bool(support))
        elif shared and not has(r"\b(?:another|other|different|separate|unrelated)\b", n):
            return exclude("1f.corrected", "后句更正了同名服务的时效")
        elif not protected:
            return result("Check", "U", "U3", "后句更正，需确认所涉服务是否相同")
    if (
        (signal or offered)
        and has(r"\b(?:shut down|closed|expired|ended|cancell?ed)\b", context["following"])
        and has(
            r"\b(?:does not|did not|doesn.t|didn.t|could not|cannot|unclear) (?:say |name |identify |specify )?which\b",
            context["following"],
        )
    ):
        return result("Check", "U", "U3", "后文没有确定关闭的是哪一个项目")
    if has(
        r"\b(?:deadlines?|cutoffs?|closing dates?|periods?|windows?) (?:for .{1,80} )?(?:has |have |had )?(?:passed|expired|lapsed|ended|elapsed|closed|was yesterday|was last|was on)\b",
        s,
    ) and not has(r"\b(?:extended|now open|reopened|replaced|new deadline)\b", s):
        return exclude("1f.expired", "办理期限已过")
    if has(
        r"\b(?:will be|is|are|was|were|has been|have been) (?:still )?(?:not (?:yet )?(?:available|open|active|accepting|approved|offered)|no longer available|cancelled|postponed indefinitely|sold out)\b",
        s,
    ):
        return exclude("1f.closed", "尚未开放或已不可用")
    if has(
        r"\b(?:i|we|she|he|they|his family|her family|the family|the couple|her husband|my wife|their daughter)\s+(?:also |still |now )?(?:plans? to|plann\w* to|hopes? to|wants? to|expects? to|is going to|was going to|intend\w* to|will try to)\b",
        s,
    ) and not has(r"\b(?:you|residents|survivors) (?:must|should|can|need)\b", s):
        return exclude("1f.plan", "命名人物计划或意愿")
    if offered and has(
        r"\b(?:may be offered|might be offered|could become available|might become available|may be available in the future|may open|expected to be announced|pending a vote|subject to approval|if approved|not yet approved|could open|hopes? to open)\b",
        s,
    ):
        return exclude("1f.proposed", "仍在商议或等待批准")
    if (signal or offered) and has(
        r"\b(?:contradictory|conflicting|inconsistent|different accounts|cannot say whether|did not specify|uncertain whether|not clear if|not clear whether|unclear if|cannot confirm whether|could not confirm if|whether it remains|no one knows whether)\b",
        s,
    ):
        return result("Check", "U", "U3", "无法判明是否仍有效")
    if (signal or offered) and has(
        r"(?:\[\s*(?:missing|lost|blank|illegible|redacted|unclear|\.\.|…)|(?:submit|send|file|exchange|give|bring) (?:the )?…)",
        s,
    ):
        return result("Check", "U", "U5", "原句缺损影响行动对象或资格")
    if (signal or offered) and has(
        r"\b(?:which (?:program|disaster|event|service|group|grant|assistance|fire)|neither (?:disaster|event|program|area|group)|either (?:group|neighborhood)|no (?:one|address|name|location|color|number|description) (?:is )?(?:specified|mentioned|given|identifies|is identified)|could not identify|did not identify)\b",
        n,
    ):
        support.append(context["next_span"])
        cross = 1
        return result("Check", "U", "U.context", "后句未确定是哪一服务、事件、受众或申请项目")
    if (
        signal
        and has(r"\b(?:return|submit|mail|send|sign|bring|upload) (?:it|one|this|that)\b", s)
        and not ref
    ):
        return result("Check", "U", "U.ref", "指代对象没有唯一的就近依据")
    if has(
        r"\b(?:i|we|she|he|they|the family|my wife|her husband|his father)\s+(?:had |already |just |once )?(?:asked|called|sought|filed|submitted|requested|applied|appealed|received|contacted|reported|brought|sent|used|left|visited|met|tried|signed|filled|registered|enrolled|completed)\b",
        s,
    ) and not has(r"\b(?:you can|must|should|if|may still|can still|residents? (?:may|can))\b", s):
        return exclude("1f.past", "往事或受访者个人回忆")
    if (
        has(r"\b(?:can help|may help|helped|might help|can be useful|might be useful)\b", s)
        and not has(PEOPLE, s)
        and not events
    ):
        return exclude("1f.benefit", "只评价工具或材料的用途")
    if has(
        r"\b(?:unaffected by|unrelated to|had nothing to do with|has nothing to do with|unconnected to|not connected to|predates the fire|same as every year)\b",
        s,
    ):
        return exclude("4c", "报道明示与灾情无关")
    if has(
        r"\b(?:one of the two (?:events|disasters|fires|documents|programs|applications|forms)|either of (?:the |these )?(?:two|both) (?:forms|disasters|events|programs)|unspecified disaster|one of several (?:grants|forms|disasters))\b",
        s,
    ) and (signal or events or offered):
        return result("Check", "U", "U4", "事件、项目或对象有多个候选")
    if (
        signal
        and has(
            r"\b(?:unclear (?:whom?|which|whether)|unclear who|could not (?:tell|say|determine|establish) which|did not say which|did not specify who|uncertain (?:whether|which)|no one knows which|has not clarified whether|could not confirm (?:which|whether))\b",
            n,
        )
        and not has(r"\b(?:separately|unrelated)\b", n)
    ):
        support.append(context["next_span"])
        cross = 1
        return result("Check", "U", "U.context", "相邻限定存在实质歧义，回读上下文")
    if (
        (signal or offered)
        and has(
            r"\b(?:second|another|conflicting|other|different)\s+(?:post|notice|bulletin|statement|flyer|announcement|message|report)\b",
            n,
        )
        and has(
            r"\b(?:closed|suspended|over|filled|taken|gone|not available|canceled|expired|no longer)\b",
            n,
        )
    ):
        support.append(context["next_span"])
        cross = 1
        return result("Check", "U", "U3", "相邻来源对开放状态有冲突")
    if has(
        r"\b(?:active evacuation order|under (?:a |an )?(?:mandatory )?evacuation order|evacuation order (?:remains|continues|is in force))\b",
        s,
    ) and not has(r"\b(?:must|should|are ordered to|have to|need to)\b", s):
        return result("Check", "U", "U2", "状态与撤离指令需分开")
    if has(
        r"\b(?:receive|take|get|obtain|apply for|access|offer|provide|distribute|reserve|accept)\b", s
    ) and has(
        r"\b(?:will not|won't|can no longer|cannot|can't|will no longer|does not|do not|is not|are not) (?:be |currently |now )?(?:able to )?(?:receive|offer|be eligible|get|obtain|apply|provide|distribute|access|reserve|accept|available)\b",
        s,
    ):
        return exclude("1f.unavailable", "没有可用服务")
    if has(
        r"\b(?:parade|college applications?|block part(?:y|ies)|county fair|soil.s ph|advance copy|rehearsal|after the drill|practice drill|leadership course|school sports|dog show|book club|cooking class|garden show|tourist visa)\b",
        s,
    ) and not has(r"\b(?:displaced|fire victims?|fire survivors?|fire relief|fire related)\b", s):
        return exclude("4c", "有独立的日常目的")
    if has(
        r"\b(?:holiday (?:mail|packages?|shipping)|library book sale|regular book sale|our newsroom|read more of our|campaign fundraising|resume workshop|resume writing|school fundraiser|library books|morning run|donate to (?:us|our newsroom)|annual fundraising drive|sweepstakes|newsroom tip|annual holiday|adopt a highway|yearbook photos?|temperatures? (?:top|reach)|sports league)\b",
        s,
    ):
        return exclude("4c", "普通活动、媒体自身或无关服务")
    if has(
        r"^(?:volunteer work|volunteers?|volunteer (?:groups?|help|drivers?|activities)) (?:peaked|helped|have|had|were|did|was|delivered|carried|arrived|showed|sent|made|spent|worked|offered|assisted)\b|\b(?:sent|counted|reported|welcomed|trained|thanked|celebrated|saw|recruited|hosted|drew)\s+(?:nearly |over |almost )?\d+[,\d]*\s+volunteers?\b",
        s,
    ):
        return exclude("1f", "仅报道志愿活动")
    if has(
        r"\b(?:tests? came back|came back (?:clean|positive|negative)|tested (?:positive|negative)|has (?:already )?(?:lived|got|filed|collected|asked|paid)|paid out|filed last|checked the status of (?:his|her))\b",
        s,
    ) and not has(r"\b(?:if |who |can |must |may |should )", s):
        return exclude("1f", "只报道过去行为或检测结果")
    if has(OFFTOPIC, s) or has(NEWSJOB, s):
        return exclude("4c", "日常通知、媒体自推、比赛、机构招聘或纪念活动")
    if scope_bad or has(FUTURE, s):
        return exclude("4a", "其他灾害或仅为一般未来备灾")
    if (
        has(PROPOSE, s)
        and has(
            r"\b(?:approved|adopted|authorized|signed into law|took effect|now in effect|now open|passed the measure)\b",
            context["following"],
        )
        and not has(
            r"\b(?:not approved|has not been approved|would be approved|expects|pending)\b",
            context["following"],
        )
    ):
        return result("Check", "U", "U3", "文中另有批准或生效信息，需确定是不是同一提案")
    if has(PROPOSE, s):
        return exclude("1f.proposed", "提议、未获批或仅有假设")
    if has(
        r"\b(?:may|might|would|could) (?:soon |eventually )?(?:propose|consider|support|approve|vote|offer|open|close|create|introduce)\b|\b(?:officials|lawmakers|the board) (?:hope|want|plan|seek)\b",
        s,
    ):
        return exclude("1f.proposed", "机构意向，尚非可操作步骤")
    if has(
        r"\b(?:has|have|had) (?:since |already |now )?(?:been )?(?:rescinded|lifted|withdrawn|closed|canceled|cancelled|expired|ended)\b|\b(?:order|warning|restriction|advisory) (?:was |is )(?:lifted|rescinded|withdrawn)\b",
        s,
    ) and not has(r"\b(?:after|once|until|unless|when|before)\b", s):
        return exclude("1f.revoked", "指令已撤回或项目已结束")
    if has(
        r"\b(?:ended|expired|closed (?:on|last|yesterday)|the deadline (?:for .{1,66} )?(?:was|passed)|has (?:already )?passed|was (?:only )?available|were (?:only )?available|was open|were open|was offered|were offered|were distributed|handed out|offered last|ran out|exhausted its)\b",
        s,
    ) and not has(
        r"\b(?:now available|can still|remain\w* (?:open|available)|until further notice|reopen\w*|extended|still open|extension|except|has been renewed|again|must now)\b",
        s,
    ):
        return exclude("1f.expired", "过往服务或期限已过")
    if has(CLOSED, s) and not has(
        r"\b(?:has reopened|now reopened|accepting again|join the waiting list|waitlist is open|deadline (?:has been |was )?extended)\b",
        s,
    ):
        return exclude("1f.closed", "当前项目已满、停止、过期或关闭")
    if (
        has(
            r"\b(?:is|has|was|had) (?:since |now |already )?(?:been )?(?:lifted|withdrawn|rescinded|revoked|closed|canceled|cancelled|expired|ended)\b|\bno longer (?:applies|accepts|taking|available|in effect)\b",
            n,
        )
        and has(r"^(?:that |this |the |it |but |however|as of )", n)
        and not has(r"^(?:the |that )?(?:other|second|another|different|new) ", n)
    ):
        same = has(
            r"^(?:(?:but|however),? )?(?:(?:that|the|this|its) )?(?:order|requirement|warning|rule|advisory|notice|ban|directive|instruction|restriction)\b",
            n,
        ) and has(r"\b(?:told|ordered|instructed|order|warning|advisory|must|boil|evacuate|avoid)\b", s)
        same = same or (
            has(
                r"^(?:the |that |this )?(?:program|fund|grant|center|clinic|application window|offer|service|it)\b",
                n,
            )
            and has(r"\b(?:grant|program|assistance|aid|fund|center|clinic|service|offer|apply)\b", s)
        )
        same = same or same_named_program(s, n)
        if same and not has(r"\b(?:still|remains? open|reopened)\b", s):
            support.append(context["next_span"])
            cross = 1
            return exclude("N1.next", "后句明确撤回同一指令或关闭同一项目")
    if has(
        r"\b(?:cannot|can't|can not|are not allowed to|are not eligible to|no longer eligible to|may no longer|can no longer|are unable to|could not|couldn't|weren't able to)\b.{0,24}\b(?:receive|claim|collect|apply|register|file|enroll|submit|request|qualify|receive|obtain|pick up|use|access|seek|visit|call|sign up)\b",
        s,
    ):
        return exclude("1f.denied", "明确无资格、无法办理或关闭")
    if has(
        r"\b(?:never (?:received|filed|heard|applied|got|arrived|sent|reached|moved)|used to (?:have to|need to)|was once able to)\b",
        s,
    ):
        return exclude("1f.past", "否定已发生的经历")
    removed = re.search(REMOVED, s, re.I)
    # 只取消前置条件时，后续办理仍有意义。取消的恰是办理动作时排除。
    if removed and not has(
        r"\b(?:be|own|have|provide|submit|show|bring|pay|live|prove|present|wait|register|carry)\b.{0,96}\b(?:to|in order to) (?:apply|qualify|receive|request|file|register|appeal|enroll)\b",
        s[removed.end() :],
    ):
        return exclude("1f.waived", "该项行为已不再需要")
    if has(r"\b(?:policy|plan|coverage|insurer) may (?:cover|pay|reimburse)\b", s):
        return result(
            "Stored", "R0", "3d.partial", "权益描述，没有流程或接入信息", "service_only", addr="service"
        )
    if ref == "ambiguous":
        return result("Check", "U", "U5", "相邻句有多个可能的对象")
    if has(r"(?:don.t|do not|never) let .{0,35}\b(?:claim forms?|forms?|paperwork)\b.{0,22}\bsit\b", s):
        return result("Check", "U", "U5", "无法确定要求填写、递交还是跟进")
    if has(r"\bevacuati\w* (?:orders?|warnings?) (?:is|are|remain\w*) in (?:effect|place)\b", s):
        return result("Check", "U", "U2", "只给出状态，需判断指令范围")
    if question and (
        not resolved
        or (
            nview.startswith("no")
            and has(r"\b(?:apply|file|submit|request|receive|claim|appeal|enroll|register|qualify)\b", s)
        )
    ):
        return exclude("1d", "提问没有明示答案")
    if (
        has(r"\b(?:approval|provision|award|announcement|delivery|announcement of|funding for)\b", s)
        and has(r"\b(?:allocated|awarded|approved|announced|earmarked|offered to pay|set aside)\b", s)
        and not signal
        and not has(r"\b(?:at |until |through |by |available to )", s)
    ):
        return exclude("1f.resource", "只描述机构的资源安排")
    if (
        has(
            r"\b(?:reportedly |allegedly )?(?:applied|filed|submitted|evacuated|sought|spent|received|visited|collected|paid|requested)\b",
            s,
        )
        and not has(SIGNAL, s)
        and not signal
    ):
        return exclude("1f.past", "仅叙述既往行为")
    if (
        has(
            r"\b(?:were|was|once|last (?:year|month|week)|on jan(?:uary)?\.? \d+)\b.{0,48}\b(?:told|asked|advised|warned|ordered|urged|eligible|permitted|able)\b",
            s,
        )
        and not signal
    ):
        return exclude("N1", "只转述先前已结束的安排")
    if has(GENERIC, s) and not has(
        r"\b(?:hang up|call|check (?:the |a |your )?(?:license|number|status|credentials)|apply for|test (?:the |your )?(?:soil|water)|[dr]eport (?:the |a )?scam|wear (?:a |an )?mask)\b",
        s,
    ):
        return exclude("3a.3b", "仅笼统提醒或警告，没有下一步")
    if (
        has(
            r"\b(?:require[sd]? (?:a )?(?:photo id|proof)|proof of [\w ]+ (?:is|will be) required|without proof of|need a temporary foster|need (?:a |an )?(?:car|house|place to stay))\b",
            s,
        )
        and not complement
    ):
        return exclude("N4", "仅称所需材料或需求")
    if has(r"\b(?:call|contact) (?:the )?irs\b", s) and not has(
        r"\b(?:fire\w*|casualty|disaster|wildfire\w*|burned|losses|survivors?|866.562.5227)\b", s
    ):
        return exclude("P26", "税务通知本身不足以建立灾害关联")
    if (
        has(r"\b(?:how to)\b", s)
        and not has(r"\b(?:can|must|please|should|need to|follow|steps to)\b", s)
        and len(s.split()) <= 12
    ):
        return exclude("2.3", "仅为主题标题")
    if has(
        r"\b(?:orders?|road|beach|park|bridge|highway|zone|area) (?:is |are )?(?:still )?closed\b", s
    ) and not has(SIGNAL, s):
        return exclude("1f.status", "只报告状态")
    if has(
        r"\b(?:state regulators?|government officials?|the director|the department|first responders?|companies|local officials?|state officials?|representatives?)\s+(?:announced|approved|received|reported|proposed|plan|delivered|paid|ordered|are working|expect|will|hope|say)\b",
        s,
    ) and not has(
        r"\b(?:you|residents|families|renters|owners|homeowners|evacuees|survivors) (?:should|can|must|may)\b",
        s,
    ):
        return exclude("2e", "机构提供的统计或工作动态")
    if pub and (
        signal
        or has(
            r"\b(?:seeking volunteers?|inviting|can be made|registration is open|gift buys|donations? (?:are |is )?(?:needed|welcome|accepted|encouraged)|support the|needed|join|invited|drop off|bring|tell them|please|check in|look in|hold off|to help|send|welcome|text|foster|come sift|show up|donate|give|contribute|sign up|testify|lend a hand)\b",
            s,
        )
    ):
        return result(
            "Stored",
            "P",
            "2c",
            "公众给予、帮助或参与，单独保存",
            {
                "K-PUB1-01": "do_not_donate" if direction == "avoid" else "public_donate",
                "K-PUB2-01": "public_volunteer",
                "K-PUB3-01": "public_participate",
            }[pub],
        )
    if pub:
        return exclude("1f.public_report", "只报道公众行为")
    if has(
        r"\b(?:landlords?|firms?|the county|the city|agencies|contractors|businesses|park managers) (?:should|can|must|may)\b",
        s,
    ) and not has(
        r"\b(?:residents?|renters?|you|families) (?:should|can|must|may)\b|\b(?:if|when|once) (?:tenants?|renters?|residents?|you|homeowners?|families) (?:ask|apply|submit|file|request|notify|sign|call|contact)\b",
        s,
    ):
        agency = True
    if has(
        r"\b(?:the governor|mayor|lawmakers?|government leaders?|city officials?|advocates?) (?:asked|urged|encouraged|called on|told) (?:the )?(?:lenders?|banks?|companies|builders?|utilities|agency|school boards?|insurers?|congress|city|county)\b",
        s,
    ):
        agency = True
    if has(
        r"\b(?:at (?:this|the) (?:fair|gallery|show|exhibit|museum)|in the (?:\w+ )?gallery|on display|commemorat\w+)\b",
        s,
    ) and has(r"\b(?:see|visit|display|commemorate)\b", s):
        return exclude("4d", "观展或纪念")
    if (
        not has(
            r"\b(?:displaced|fire (?:victims?|survivors?)|fire affected|fire related|fire relief)\b", s
        )
        and has(
            r"\b(?:regular (?:calendar|schedule|recreation)|annual (?:event|festival|fair|swim|race)|routine (?:notice|reminder)|weekly (?:activities|calendar))\b",
            p,
        )
        and not has(FIRE, s)
    ):
        return exclude("4c", "相邻标题明确指向日常活动")
    if (
        agency
        and offered
        and has(
            r"^(?:the )?(?:fema|sba|county|agency|city|state) (?:grants?|programs?|funds?|assistance|aid|relief|loans?|benefits?|support|services?)\b",
            s,
        )
        and has(r"\b(?:available|open|due|closes?|ends?|expires?|until|through|for)\b", s)
    ):
        agency = False
    if agency and not (
        offered
        and beneficiary
        and has(
            r"\b(?:free|available|offer\w*|handing out|distribut\w*|provid\w*|giving out|open|for survivors|for evacuees)\b",
            s,
        )
    ):
        return exclude("2e", "执行者是机构、企业或工作人员", "business_or_official")
    if has(REMOVED, s) and has(r"\bto (?:apply|file|request|register)\b", s):
        direction = "do"
    if (
        direction == "avoid"
        and not safe_safety
        and not k.startswith(("K-R01", "K-R02", "K-R03", "K-R05", "K-R13"))
        and not has(r"\b(?:contaminated|dangerous|contamination|dust|emergency|unsafe|health)\b", s)
    ):
        return exclude("3c", "一般次序、礼仪或会议禁令")
    if has(r"\b(?:closed|open) (?:road|beach|zone)\b", s) and not signal:
        return exclude("1f", "仅有道路或场所状态")
    if (
        has(
            r"\b(?:they|you|applicants?)\s+(?:can|may|should)\s+(?:still\s+)?(?:apply|register|sign up)(?: online| now| today)?[.!]?\s*$",
            s,
        )
        and not ref
    ):
        if has(CLOSED, p):
            return exclude("1f.closed", "上句说明唯一关联项目已关闭")
        return result("Check", "U", "U5", "缺少可定位的项目")
    # 对隐含服务入口将动作与接入条件分开。无具体动作时才允许用 S 通道。
    direct = signal and not has(
        r"\b(?:can|may|could|might|will|are able to)\s+(?:also |now |still )?(?:get|receive|access|qualify|be eligible)\b",
        s,
    )
    if has(r"\b(?:can|may) (?:get|receive|access)\b", s) and complement:
        direct = True
    if has(
        r"\b(?:deadline|last day|cutoff|closing date) (?:for|to submit) (?:the |all |your )?(?:applications?|enrollment|registration|claims?|requests?|appeals?)\b",
        s,
    ):
        signal = True
        direct = True
    if (
        has(
            r"\b(?:get (?:a |an )?(?:test|appraisal|blood test|estimate|permit)|get (?:out|away|ready)|get tested|apply for|submit (?:a |the |your )?(?:form|application))\b",
            s,
        )
        and signal
    ):
        direct = True
    if has(
        r"\b(?:(?:applications?|requests?|enrollment|registration|intake|signups?) .{0,65}(?:are|is) (?:now |still )?(?:open|due|being accepted)|last day to (?:apply|file|submit|register)|deadline to (?:apply|file|submit|register)|can be (?:reserved|requested|picked up)|(?:mandatory|compulsory) evacuation|evacuation is mandatory)\b",
        s,
    ):
        direct = True
    if has(
        r"\b(?:open to|are (?:being |now )?distributed|available|are on hand|handing out|giving out|can be found|deadline for|are at the|will be at|free .* (?:at|through))\b",
        s,
    ) and not (
        complement
        or has(r"\b(?:wear|use|buy|find|take|bring|call|test|pick up|wearing|attend)\b", s)
        and signal
    ):
        direct = False
    if signal and has(
        r"\b(?:applications?|requests?|enrollment|registration|intake|signups?)\b.{0,80}\b(?:open|due|accepted|close|end|must be received|must be submitted)\b",
        s,
    ):
        direct = True
    if has(r"\b(?:how|whether|if) (?:you |they )?qualify\b", s) and has(
        r"\b(?:see|check|find out)\b", s
    ):
        direct = True
    if has(r"\b(?:said|says|told|announced|reported)\b", s) and not signal and not offered:
        return exclude("1f", "无指导性言语")
    if has(
        r"\b(?:who|that|if|when|once) (?:(?:you|they|renters|families|owners|survivors) )?(?:file|fill|submit|register|sign|call|ask|contact|apply|notify|return|bring|replace|pick)\w*\b",
        s,
    ):
        direct = signal
    if has(
        r"\b(?:deadline|last day|cutoff|closing date) (?:for|to submit) (?:the |all |your )?(?:applications?|enrollment|registration|claims?|requests?|appeals?)\b",
        s,
    ):
        direct = True
    if (
        signal
        and events
        and has(
            r"\b(?:if|when|once|provided|after) (?:the |some |affected |displaced )?(?:renters|owners|residents|families|they|you|tenants|applicants|households|parents|evacuees|customers|people) (?:file|sign|submit|provide|complete|return|ask|mail|pay|forward|bring|request|register|apply|notify|send|call|enroll)\b",
            s,
        )
    ):
        direct = True
    if resolved and nview.startswith("yes"):
        direct = True
    if (
        not direct
        and offered
        and not has(
            r"\b(?:no longer|sold out|closed|rumor|announced last year|expects to|aims to|plans? to|propos\w*|used to|could have|has money|received|paid|sold|spent|ordered|last month|last year)\b",
            s,
        )
    ):
        # 从同一段近期明确指代取证。越段仅接受“这些/那些”与同一受众实词，不能凭报道大意推定。
        if not beneficiary:
            for left, right in context["earlier"]:
                near = clean(body[left:right])
                if has(OTHER, near) or has(CLOSED, near):
                    break
                if not (
                    has(AUD, near)
                    or has(
                        r"\b(?:children|students?|workers?|seniors?|members?|families|patients?)\b.{0,60}\b(?:lost|burned|destroyed|laid off|evacuated|displaced|forced to leave|who fled)\b",
                        near,
                    )
                ):
                    continue
                explicit = extract(
                    r"\b(?:those|these|such|the same) (?:households?|children|families|survivors?|people|students?|workers?|residents?|parents?|seniors?|evacuees?|tenants?|renters?)\b",
                    s,
                )
                assigned = explicit and re.search(r"\b" + re.escape(explicit.split()[-1]) + r"\b", near)
                bridge = has(
                    r"\b(?:those|these|such|the affected) (?:families|residents|people|tenants|households)\b",
                    p,
                ) and not has(r"\n\s*\n", body[right:a])
                if assigned or (bridge and has(r"\b(?:serve|aid|assist|help|support|for|benefit)\b", p)):
                    beneficiary = True
                    support.append([left, right])
                    cross = 1
                    if bridge and context["prev_span"]:
                        support.append(context["prev_span"])
                    break
        if (
            not beneficiary
            and nxt
            and has(AUD, n)
            and has(
                r"^(?:they|it|those|these|the (?:service|offer|program|distribution|center|supplies|event|masks?|food|benefits?|help|aid|beds?|meals?|places?|items?|appointments?|slots?|grants?|vouchers?|kits?)) (?:are|is|will be|serves?|can be used by|help\w*)\b",
                n,
            )
            and not has(OTHER, n)
            and not has(CLOSED, n)
        ):
            beneficiary = True
            cross = 1
            support.append(context["next_span"])
        if (
            not beneficiary
            and prev
            and not has(CLOSED, p)
            and not has(
                r"\b(?:ended|expired|closed|discontinued|unavailable|no longer|canceled|cancelled)\b", p
            )
            and has(AUD, p)
            and has(
                r"\b(?:help|assistance|services?|resources?|aid|free|offered|available|for|supplies|relief|pickup|here is|options|focus(?:es|ing)? on|targeting|aimed at|geared toward|serving)\b",
                p,
            )
            and not has(OTHER, p)
        ):
            beneficiary = True
            cross = 1
            support.append(context["prev_span"])
        if (
            not access_data
            and nxt
            and not (
                has(
                    r"\b(?:grants?|loans?|funds?|programs?|services?)\b.{0,32}\b(?:and|or)\b.{0,32}\b(?:grants?|loans?|funds?|programs?|services?)\b",
                    s,
                )
                and has(r"^(?:they|it|the deadline)", n)
            )
            and has(
                r"^(?:it |they |the(?:se)? (?:center|office|site|program|sessions?|clinic|distribution|event|pickup|service|masks?|supplies|deadline|cutoff|last day|final day|closing date|sole access route|access route|only way|only portal|only contact|access point|last date) |hours|where|when|location|open |until |through |from |on |at )",
                n,
            )
            and not has(OTHER, n)
            and not has(CLOSED, n)
        ):
            refers = has(
                r"^(?:the )?(?:deadline|cutoff|closing date|final day|last day) for (?:that|this|the same) (?:help|aid|fund|service|offer|benefit|program|relief|grant|voucher|subsidy|application)\b",
                n,
            )
            other_deadline = (
                has(r"^(?:the )?(?:deadline|cutoff|closing date|final day|last day) for", n)
                and not refers
                and (
                    choose_core(n, [], lex) != k
                    or has(
                        r"\b(?:board|annual report|budget|press|bids?|votes?|audit|contractors?|reimbursements? to the agency)\b",
                        n,
                    )
                )
            )
            if access(nxt) and not other_deadline:
                # 不把下一项服务的期限嫁接给这一项。
                if not has(
                    r"\b(?:other|second|different|another|instead|interviews?|unrelated|separate|deadline for (?:a |the )?(?:different|other))\b",
                    n,
                ):
                    data = details(original + " " + nxt)
                    access_data = data["access"]
                    cross = 1
                    support.append(context["next_span"])
        if (
            not beneficiary
            and has(
                r"\b(?:homes?|households?|students?|children|customers?|patients?|drivers?|neighborhoods?|communities|owners?)\b",
                s,
            )
            and (has(LOCAL, s) or has(FIRE, s))
        ):
            beneficiary = True
        k = offer_core(s, k)
        if beneficiary and access_data:
            if has(
                r"\b(?:in the past|previously|during the first week|at the time|in the weeks after)\b", s
            ) and not has(r"\b(?:currently|still (?:open|available)|now)\b", s):
                return result("Check", "U", "U3", "需确认是否仍可用")
            if k == "OTHER":
                k = (
                    "K-R12-01"
                    if has(r"\bcent(?:er|re)s?\b", s)
                    else "K-R09-05" if has(r"\bsessions?\b", s) else "OTHER"
                )
            return result("Yes", "S", "3d", "明确受益人、可使用的服务和具体入口", addr="service")
        if (
            beneficiary
            or access_data
            or has(r"\b(?:qualify|may be eligible|eligible for|insurance policy)\b", s)
        ):
            return result(
                "Stored",
                "R0",
                "3d.partial",
                "无可定位入口" if not access_data else "缺受益人依据",
                "service_only",
                addr="service",
            )
    if not direct:
        if (
            hits
            and any(h["route"] == "review" for h in hits)
            and has(
                r'^(?:[\s"“‘*•\-\d.):]*)(?:[a-z]+(?:ing)? (?:up|in|on|your|the|to|off|a|an|out|at|all|from|with|for|away|every)|(?:after|when|if|before|once|as soon as) (?:you|they|your))\b',
                s,
            )
            and not has(
                r"\b(?:he|she|already|yesterday|last week|in the past|used to|previously|were|was|had|recalled|history|research shows|will be|said they|reported)\b",
                s,
            )
        ):
            return result("Check", "U", "U.lexical", "出现待核动宾，但指导语气尚不明确")
        if (
            has(
                r"\b(?:applications?|requests?|enrollment|registration|paperwork|forms?)\b.{0,70}\b(?:opened|open|begin|due|accepted|deadline|will close|ends?)\b",
                s,
            )
            and k != "OTHER"
            and not has(r"\b(?:closed|last year|last month|plans? to)\b", s)
        ):
            return result("Check", "U", "U2", "名词表达，核对申请对象和适用性")
        if has(r"\b(?:may qualify|may pay for|may be eligible|entitled to|eligible for)\b", s):
            return result("Stored", "R0", "3d.partial", "只有资格或权益", "service_only", addr="service")
        if has(
            r"\b(?:advice|safer|recommended|responsibility|how to|tips? for|best option|a good way|due by|to do so|the key|the trick|a chance to|need only|to be safe|a way to|makes sense|a reminder|needed to|will need)\b",
            s,
        ) and (hits or k != "OTHER"):
            return result("Check", "U", "U2", "核实是否为间接建议")
        if has(r"\b(?:may qualify|may pay for|may be eligible|entitled to|eligible for)\b", s):
            return result("Stored", "R0", "3d.partial", "只有资格或权益", "service_only", addr="service")
        if (
            has(r"\b(?:told|ordered|urged|instructed|advised)\b", s)
            and hits
            and not has(r"\b(?:in 20\d\d|last year|yesterday)\b", s)
        ):
            return result("Check", "U", "N1", "过去指令是否仍适用")
        if (
            has(
                r"\b(?:recommended|advisable|safer than|to do so|worth|a way to|worthwhile|an option|needed to|to be on the safe side)\b",
                s,
            )
            and k != "OTHER"
        ):
            return result("Check", "U", "U2", "需核对间接建议")
        return exclude("1f", "没有面向居民的可执行指令或可用服务")
    if has(
        r"\b(?:how many|already filed|previously submitted|is considering|had to|was going to|couldn.t|would have)\b",
        s,
    ) and not has(r"\b(?:you can|residents can|must still|can still|must now)\b", s):
        return exclude("1f", "个人经历或假设")
    if (
        has(r"\b(?:last year|yesterday|in january|last month)\b", s)
        and has(r"\b(?:told|urged|asked|advised|ordered)\b", s)
        and not has(r"\bstill\b", s)
    ):
        return exclude("N1", "过往一次性要求")
    if has(r"\b(?:proposed|would|might)\b", s) and not has(r"\b(?:should|you can|residents can)\b", s):
        return result("Check", "U", "U3", "资格或开放状态未决")
    if k.startswith("K-PUB"):
        return result("Stored", "P", "2c", "公共请求或听证会，不纳入居民行动", "public_participate")
    if k == "OTHER" and has(
        r"\b(?:applications?|registration|filings?|requests?|enrollment) for\b.{0,68}\b(?:are|is) (?:due|open|accepted)\b",
        s,
    ):
        k = offer_core(s, "OTHER")
    if k == "OTHER":
        if has(
            r"\b(?:fit|filter better|cost more|accepting enrollment|coverage of the fire|vote in the election)\b",
            s,
        ):
            return exclude("3a", "未出现明确恢复动作")
        if action_cues(s) and (has(SIGNAL, s) or has(FIRE, s) or incident):
            return result("Check", "U", "U5", "可能是词表外行动，需开放核对")
        return exclude("3a", "缺少可识别动宾")
    if (
        has(
            r"\b(?:you (?:can|should|could) |please )?(?:help out|be careful|learn more|be patient)\b", s
        )
        and not complement
    ):
        return exclude("3a", "缺乏具体步骤")
    if has(r"\b(?:after school|summer camp|school registration|back to school)\b", s) and not (
        affected or has(FIRE, s) or has(r"\b(?:displaced|school closure)\b", base)
    ):
        return result("Check", "U", "4c", "需核查学校与灾情联系")
    if has(r"\b(?:ordinary|regular|annual|weekly|usual|routine)\b", s) and not (
        affected or has(FIRE, s)
    ):
        return result("Check", "U", "4c", "可能为普通通知")
    if k in ("K-R15-01", "K-R15-02", "K-R06-11", "K-R09-02", "K-R09-04") and not (
        affected
        or has(FIRE, s)
        or local
        or has(FIRE, p)
        or has(AUD, p)
        or has(r"\b(?:disaster|displaced)\b", s)
    ):
        return result("Check", "U", "4c", "需要更多事件证据")
    if (
        has(r"\b(?:get|receive|qualify|obtain|access)\b", s)
        and not events
        and not complement
        and not access_data
        and has(SERVICE, s)
        and not has(r"\b(?:tested|appraisal|evacuate|leave|test|check|avoid|wear|keep|pay|prevent)\b", s)
    ):
        return result("Stored", "R0", "3d.partial", "描述所得，缺入口", "service_only", addr="service")
    rows = []
    for core, rx, d in split_objects(s, k):
        if not d or (core != "K-R03-05" and rx):
            d = direction
        hs = [h for h in hits if h["core"] == core]
        compatible = [h for h in hs if ("AFF" if d == "do" else "PROHIB_PROT") in h["polarity"]]
        safehit = any(h["route"] == "candidate" for h in compatible)
        # 直接句式+项目对象是独立的语言规则，并非第二套独立验证。
        cue = bool(lex.guide[core].search(plain(base)))
        linguistic = (
            (
                cue
                and (
                    action_cues(s)
                    or has(r"\b(?:apply|collect|file|submit|download|pick up|register)\b", s)
                    or bool(rx)
                )
            )
            or (cross and cue)
            or bool(rx)
        )
        if linguistic and not rx and choose_core(base, [], lex) != core:
            linguistic = False
        if (
            has(
                r"\b(?:swim|touch|handle|enter|drink|use|drive|pick up|walk through|step on|move|collect)\b",
                s,
            )
            and d == "do"
            and core in {"K-R03-13", "K-R02-04"}
            and not has(r"\b(?:avoid|away|out of|stay off|report|safe to|after clearance)\b", s)
        ):
            rows.append(
                out(
                    "Check",
                    "U",
                    "U6",
                    "容易混淆危险行为与避免危险，核实方向",
                    core=core,
                    rx=rx,
                    direct=d,
                )
            )
            continue
        if cross and s.endswith("?") and has(r"\b(?:sleep|return|use|drink|stay)\b", s):
            linguistic = True
        structured = any(z["core"] == core for z in events)
        if (
            has(
                r"\b(?:applications?|requests?|enrollment|registration|filings?) for\b.{0,72}\b(?:are|is) (?:due|open|accepted)\b",
                s,
            )
            and offer_core(s, "OTHER") == core
        ):
            linguistic = True
        if safehit or linguistic or structured:
            rule = (
                "A.object"
                if rx
                else (
                    "A.ref"
                    if objcontext
                    else "A.frame" if structured else "A.pattern" if safehit else "A.syntax"
                )
            )
            rows.append(
                out(
                    "Yes",
                    "A",
                    rule,
                    "限定内模板和指导句式" if safehit else "明确的指令结构和独立对象线索，仍须人核",
                    core=core,
                    rx=rx,
                    direct=d,
                )
            )
        else:
            rows.append(
                out("Check", "U", "U5", "动宾、来源权限或方向不足，候选送核", core=core, rx=rx, direct=d)
            )
    return rows, trace


def analyze(lex, text, limit=None):
    """仅向后续处理传递候选与分句记录，原始字段不对外返回。"""
    lines = list(sentences(text))
    mentions = []
    trace = []
    incident = has(LOCAL, text) and has(FIRE, text)
    header = None
    for i, (a, b) in enumerate(lines):
        # 列表须有明确导语和项目符号。遇到新标题、段落正文或非条目即停止继承。
        current = text[a:b]
        item = has(r"^[\s]*(?:[•·*‣—–-]|\d{1,2}[.)])\s*", current)
        list_scope = header if item else None
        if not item:
            header = (
                (a, b)
                if len(current) < 180
                and (
                    current.rstrip().endswith(":")
                    or has(
                        r"^(?:resources?|offers?|help|services?|opportunities|assistance) for\b", current
                    )
                )
                and has(AUD, current)
                else None
            )
        if item and i and text[lines[i - 1][1] : a].count("\n") > 2:
            list_scope = header = None
        spanprev = lines[i - 1] if i > 0 and not has(r"\n\s*\n", text[lines[i - 1][1] : a]) else None
        spannext = (
            lines[i + 1]
            if i < len(lines) - 1 and not has(r"\n\s*\n", text[b : lines[i + 1][0]])
            else None
        )
        p = text[slice(*spanprev)] if spanprev else ""
        n = text[slice(*spannext)] if spannext else ""
        earlier = [(c, d) for c, d in reversed(lines[max(0, i - 2) : i]) if len(text[d:a]) < 650]
        prior2 = " ".join(clean(text[c:d]) for c, d in earlier if not has(r"\n\s*\n", text[d:a]))
        following = " ".join(
            clean(text[c:d]) for c, d in lines[i + 1 : i + 4] if not has(r"\n\s*\n", text[b:c])
        )
        context = dict(
            text=text,
            list_scope=list_scope,
            next_block=(lines[i + 1] if i + 1 < len(lines) and not spannext else None),
            earlier=earlier,
            prior2=prior2,
            following=following,
            sentence_begin=a,
            si=i + 1,
            prev=p,
            next=n,
            prev_span=spanprev,
            next_span=spannext,
            incident=incident,
        )
        for u, v in parts(text[a:b]):
            rows, h = code_one(lex, (a + u, a + v), context, limit)
            for row in rows:
                if not row["anchor"] or text[row["start"] : row["end"]] != row["anchor"]:
                    raise ValueError("锚点没有对应的原文")
                row["step_id"] = ""
                mentions.append(row)
            trace.append(h)
    # 没有独立识别到行动的后续渠道，只有唯一指代时才补入前项。
    for i, m in enumerate(mentions):
        if m["status"] != "Yes" or m["kind"] != "A":
            continue
        si = next((ix for ix, (a, b) in enumerate(lines) if a <= m["start"] < b), -1)
        if si < 0 or si + 1 >= len(lines):
            continue
        a, b = lines[si + 1]
        s = text[a:b]
        if has(r"\n\s*\n", text[lines[si][1] : a]) or not has(
            r"^(?:the deadline (?:is|for this)|it (?:is due|closes)|(?:the )?(?:forms?|applications?) (?:are due|must be received)|the number is|the (?:website|address) is|by (?:mail|phone)|the phone number is)\b",
            s,
        ):
            continue
        if (
            len(
                [
                    v
                    for v in mentions
                    if lines[si][0] <= v["start"] < lines[si][1]
                    and v["status"] in ["Yes", "Check", "Stored"]
                ]
            )
            != 1
        ):
            continue
        if has(r"\b(?:other|another|different|separate|instead|also offers?|however|whereas)\b", s):
            continue
        extra = details(s)
        if extra["access"]:
            m["support"].append([a, b])
            m["cross_sentence"] = 1
            for name, val in extra["access"].items():
                m["access"].setdefault(name, val)
            m["channel"] = "|".join(
                dict.fromkeys(t for t in (m["channel"] + "|" + extra["channel"]).split("|") if t)
            )
            if not m["deadline"]:
                m["deadline"] = extra["deadline"] or extra["time"]
    step_ids = {}
    for m in mentions:
        # 这里的证据末位只来自机器曾用的分句，不当作人工判定最早足以确认的位置。
        m["auto_context_end"] = max([m["clause_span"][1]] + [q[1] for q in m["support"]])
        m["access_kind"] = "|".join(
            sorted({"deadline" if t == "time" and m["deadline"] else t for t in m["access"]})
        )
        m["review_needed"] = True
        if m["status"] == "Yes" or m["kind"] == "P":
            sig = tuple(
                m[k].casefold()
                for k in ("core_id", "act", "object", "actor", "direction", "instance", "condition")
            )
            m["step_id"] = step_ids.setdefault(sig, f"s{len(step_ids)+1:04d}")
    for m in mentions:
        for field, key in [("verb_span", "surface_act"), ("object_span", "surface_object")]:
            if m[field] and text[slice(*m[field])] != m[key]:
                raise ValueError("原文位置与证据不符")
        if text[m["start"] : m["end"]] != m["anchor"]:
            raise ValueError("锚点位置不符")
    return mentions, trace
