"""防护措辞的限定和并列关系。只接受有明确对象和指引语气的完整结构。"""
import re

from .choices import _act

_HEAD = (r"\s*(?:[•*–—-]\s*)?(?:please\s+)?"
         r"(?:(?:you|residents|homeowners|property owners) (?:should|may|can|must) )?")
_END = r"\s*[.!]?\s*"
# 各项均核对整个语句。动作、对象及受限条件的位置由具名组给出。
_SINGLE = [
    ("clear_drainage", "K-R01-06", "do", r"(?P<v>clear) (?P<o>drainage paths?|drainage channels?)"),
    ("use_sandbags", "K-R01-06", "do", r"(?P<v>use) (?P<o>sandbags) "
     r"(?P<purpose>to (?:direct|divert) runoff(?: and protect (?:structures|property|buildings))?)"),
    ("limit_outdoors", "K-R03-07", "avoid", r"(?P<v>limit|reduce) (?P<o>outdoor activit(?:y|ies))"
     r"(?: and (?P<wear>wear) (?:an? |your )?(?P<gear>(?:N95 )?(?:mask|respirator))(?: (?P<when>if needed))?)?"),
    ("protect_from_ash", "K-R03-10", "avoid", r"(?P<v>keep) (?P<o>(?:children and pets|pets and children) "
     r"away from (?:ash[- ]covered areas|ash|soot))(?: to prevent (?:ingestion|inhalation)(?: or inhalation)?)?"),
    ("wet_cleaning", "K-R03-02", "do", r"(?P<method>use a (?:damp|wet) cloth) to (?P<v>clean|wipe) "
     r"(?P<o>(?:hard |indoor )?surfaces)(?: (?:like|such as) (?P<examples>(?:counters?|countertops?|shelves|furniture)"
     r"(?:(?:, |,? and )(?:counters?|countertops?|shelves|furniture))*))?"),
    ("arrange_water_test", "K-R03-06", "do", r"(?P<v>have|get) (?P<o>(?:the |your )?(?:well |tap |drinking )?water "
     r"tested for contaminants)(?:, as wildfires can introduce [^.;!?]+)?"),
    ("avoid_planting", "K-R03-12", "avoid", r"(?:avoid|refrain from) (?P<v>planting|growing) "
     r"(?P<o>(?:food )?crops in contaminated soil)"),
    ("avoid_cleanup_alone", "K-R03-02", "avoid", r"(?P<if>if hazardous materials are present), "
     r"(?:you (?:should|must) not|do not) (?P<v>attempt|undertake) (?P<o>clean[- ]?up without professional (?:help|assistance))"),
    ("test_soil", "K-R03-04", "do", r"(?P<if>if you(?:['’]re| are) concerned about (?P<topic>soil) contamination), "
     r"consider (?P<v>testing) (?P<o>it) for contamination(?: and avoid disturbing the soil(?: to prevent [^.;!?]+)?)?"),
    ("raised_beds", "K-R03-12", "do", r"(?P<if>if you plan to garden(?: or use the soil for other activities)?), "
     r"consider (?P<v>building|using) (?P<o>raised beds(?: or containers)?)"
     r"(?: (?P<purpose>to create a barrier between (?:potentially )?contaminated soil and [^.;!?]+))?"),
    ("heed_closures", "K-R01-03", "do", r"(?:continue to )?(?P<v>adhere to|respect|observe|obey) "
     r"(?P<o>(?P<one>road closures)(?: and (?P<two>evacuation orders))?)"),
]
_FRAMES = [(op, core, direction, re.compile(_HEAD + pattern + _END, re.I))
           for op, core, direction, pattern in _SINGLE]


_AIR = re.compile(
    r"\s*(?:[•*–—-]\s*)?(?:(?P<if>(?:if|when) (?:the )?air quality is (?:poor|bad|unhealthy)),\s*)?"
    r"(?P<lead>" + _HEAD + r")(?P<v>stay|remain) (?P<o>indoors|inside)(?: (?P<extent>as much as possible))?"
    r"(?: and (?P<keep>keep) (?P<windows>(?:the |your )?windows(?:/doors| and doors)? closed))?" + _END, re.I)
_WATER = re.compile(
    _HEAD + r"(?:do not|don[’']t|never) (?:attempt to |try to )?(?P<v>cross|enter) (?P<o>flooded (?:areas|roads))"
    r"(?: and (?:never|do not|don[’']t) (?P<enter>enter|cross) (?P<water>(?:moving|flood) water)"
    r"(?: (?P<how>on foot or in a vehicle))?)?" + _END, re.I)


def actions(s):
    for op, core, direction, pattern in _FRAMES:
        m = pattern.fullmatch(s)
        if not m:
            continue
        fields = m.groupdict()
        p = _act(m, op, core, direction=direction)
        for key in ("purpose", "method", "topic", "examples"):
            if fields.get(key):
                p["referent" if key == "topic" else key] = m.span(key)
        if fields.get("if"):
            p["scope_if"] = m.span("if")
        if fields.get("two"):
            p.update(components=[m.span("one"), m.span("two")])
        if op == "raised_beds" and not fields.get("purpose"):
            # 单独的园艺做法未指明污染，不能借用全文的火灾信息把用途补全。
            p.update(core=None, related_core=core, pending=True, review_fields=["purpose"])
        if fields.get("wear"):
            yield _act(m, "wear_protection", "K-R03-01", "wear", "gear", limits=("when",))
        yield p
    if m := _AIR.fullmatch(s):
        # 空气质量条件可供两项共用，程度限定只给前项。孤立的短标题留待复读。
        if m["if"] or m["windows"] or m["extent"] or re.search(r"[A-Za-z]", m["lead"]):
            yield _act(m, "stay_indoors", "K-R03-07", limits=("if", "extent"))
            if m["windows"]:
                yield _act(m, "close_windows", "K-R03-08", "keep", "windows", limits=("if",))
    if m := _WATER.fullmatch(s):
        yield _act(m, "avoid_flood", "K-R01-05", direction="avoid")
        if m["enter"]:
            yield _act(m, "avoid_flood", "K-R01-05", "enter", "water", limits=("how",), direction="avoid")
