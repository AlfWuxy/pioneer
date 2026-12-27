"""E.3.5。把指引本身与前提、咨询内容、共同受事分开。旧版的候选和证据原样保留。"""
import re

from . import choices, guidance as g, protection, revision
from .choices import links, mixed_public, options, tie_roles


# 只处理能定位施事和动作的有限句法结构。不能从“谈到申请”补出“去申请”。
_ACTION = r"^\s*(?:[•*–—-]\s*)?(?:please\s+)?(?:(?:you|residents|homeowners|property owners|tenants|claimants) (?:should|may|can|must) )?"
_END = r"\s*[.!]?\s*$"
_DOC = re.compile(
    _ACTION + r"(?P<v>take) (?P<o>(?:clear |detailed )?(?P<n>photos?|photographs?|pictures?) of "
    r"(?:(?:all|the|your) )*(?:(?:fire[- ]|smoke[- ])?damaged (?:areas|items|belongings|property)"
    r"(?: and (?:belongings|damaged items))?|(?:fire |smoke )?damage))"
    r"(?: on your property(?: and next to your property)?)?"
    r"(?:, making (?:a|any) list of items lost or destroyed)?" + _END, re.I)
_CONSULT = re.compile(
    _ACTION + r"(?P<v>contact|call|ask) (?P<o>(?:your|the) (?:insurance (?:provider|company|agent)|insurer|adjuster)) "
    r"(?P<purpose>(?:to (?:(?:confirm|check|verify) (?:your |the )?coverage and )?(?:discuss|ask about) |about )"
    r"(?P<inner>(?:filing|submitting|opening) (?:an? |your |the )?(?:insurance )?claim))"
    + _END, re.I)
_PERMITS = re.compile(
    _ACTION + r"(?P<v>apply) for (?P<o>(?P<one>rebuilding|reconstruction|building) (?P<join>and|or) "
    r"(?P<two>temporary housing) permits?)" + _END, re.I)
_CALL = re.compile(
    _ACTION + r"(?:(?:stay tuned to|follow|monitor) [^.;!?]+?,? and )?"
    r"(?P<v>follow|heed|obey) (?P<o>(?:the )?instructions of (?:local )?(?:law enforcement|fire officials)) "
    r"(?P<if>(?:if|when) (?:told|ordered|instructed) to (?P<inner>evacuate|leave))" + _END, re.I)
_UTILITY = re.compile(
    r"^\s*claimants (?:may|can) (?P<v>submit|file) (?:an? |their )?(?P<o>claim form) (?:directly )?to "
    r"(?P<agency>SCE|Southern California Edison) (?P<if>if they are not represented by (?:an? )?(?:attorney|lawyer))"
    + _END, re.I)


# 选择退出、未交表都是既有状态。只给持有该状态的业主配对主句给出的后续操作。
_PROJECT = r"(?:the )?(?:government[- ]sponsored |public |county )?(?:fire |wildfire )?debris removal program"
_FORM = r"(?:an? |the )?(?:right of entry(?: \(ROE\))?|ROE) form"
_HIRE = re.compile(
    r"^\s*(?:(?:all|private|eligible|affected) )*(?:property owners|homeowners|owners) "
    r"(?P<if>who (?:(?:have )?opted out(?: of " + _PROJECT + r")?|"
    r"(?:(?:have )?opted out(?: of " + _PROJECT + r")?,? (?:or|and) )?"
    r"(?:did not|failed to|have not) (?:(?P<inner>submit) " + _FORM + r"|opt[- ]in to (?:that|the) program))),? "
    r"(?:must|are required to|need to) "
    r"(?:(?P<get>obtain|get) (?:a |the )?(?P<permit>(?:fire )?debris removal(?: \(FDR\))? permit) and )?"
    r"(?P<v>hire|retain|engage) (?:an? |the )?(?P<o>(?:(?:approved|specialized|licensed|private|certified),? )+contractor)"
    r"(?: (?P<deadline>by [A-Za-z]+ \d{1,2}(?:, \d{4})?))?"
    r"(?: to (?:complete|perform) the work(?: in (?:full )?compliance with [^.!?;]+)?)?" + _END, re.I)
_CHOICE = re.compile(
    r",?\s*(?:(?P<deadline>by [A-Za-z]+ \d{1,2}(?:, \d{4})?),?\s*)?(?:either )?(?P<one>opting (?:into|in to) the program) "
    r"(?P<join>or) (?P<two>opting out)" + _END, re.I)


def _acts(s):
    if m := _DOC.match(s):
        # 拍摄是动作，照片是名词。省略事项或有歧义的标题不借用其他句子的受损对象。
        yield choices._act(m, "photograph_damage", "K-R05-02")
    if m := _CONSULT.fullmatch(s):
        p = choices._act(m, "consult_insurer", "K-R05-03")
        yield dict(p, purpose=m.span("purpose"), recipient="stated", recipient_span=m.span("o"))
    if m := _PERMITS.fullmatch(s):
        p = choices._act(m, "apply_permits", "K-R08-01")
        yield dict(p, components=[m.span("one"), m.span("two")], connector=m.span("join") if m["join"].lower() == "or" else None)
    if m := _CALL.fullmatch(s):
        yield choices._act(m, "heed_evacuation", "K-R01-01", limits=("if",))
    if m := _UTILITY.fullmatch(s):
        # 接收方能确定，但仅凭该机构不能断言具体赔偿项目。
        p = choices._act(m, "utility_claim", None, limits=("if",))
        yield dict(p, recipient="stated", recipient_span=m.span("agency"), related_core="K-R09-06",
                   topic="pending", review_fields=["program"])
    if m := _HIRE.fullmatch(s):
        # 仅有退出二字而无项目、表格或许可，不能凭空认定为清障。
        if not re.search(r"\b(?:debris removal|ROE|right of entry)\b", m[0], re.I):
            return
        condition = m.span("if")
        if m["get"]:
            yield dict(choices._act(m, "obtain_debris_permit", None, "get", "permit"),
                       scope_if=condition, related_core="K-R04-02")
        p = choices._act(m, "hire_debris", "K-R04-02", limits=("deadline",))
        # 列表末尾日期能否修饰两个动作留待核查。
        if m["deadline"] and m["get"]:
            p.update(review_fields=["deadline_scope"])
        yield dict(p, scope_if=condition)


def candidates(s):
    for role, p in choices.candidates(s):
        if role == "A" and p["operation"] == "move_to_safety" and s[slice(*p["verb"])].lower() == "keep":
            # 维持通道畅通不能自动推出开始移动或移往高处。
            if re.search(r"\boff (?:the )?(?:road|street)\b", s[slice(*p["obj"])], re.I):
                p = dict(p, operation="keep_off_street")
        if role == "A" and p["operation"] == "entry_form" and (m := _CHOICE.fullmatch(s, p["end"])):
            limits = list(p.get("restrictions", []))
            if m["deadline"]:
                limits.append(m.span("deadline"))
            p = dict(p, operation="submit_entry_choice", core=None, related_core="K-R04-01",
                     cue=(p["cue"][0], m.end("two")), restrictions=limits,
                     connector=m.span("join"), components=[m.span("one"), m.span("two")])
        yield role, p
    for p in _acts(s):
        yield "A", p
    for p in protection.actions(s):
        yield "A", p


def annotate(row, p, offset, old):
    choices.annotate(row, p, offset, old)
    if p.get("components"):
        row["components"] = [g._span(offset, v) for v in p["components"]]
    for field in ("purpose", "method", "referent", "examples"):
        if p.get(field):
            row[field + "_span"] = g._span(offset, p[field])
    if p["operation"] == "limit_outdoors":
        # 限制活动量没有禁止一切外出的含义。后项“需要时”不前移到这里。
        row["restriction"] = "limit"
        row["condition_cues"] = []
    if p["operation"] == "test_soil":
        row["condition_cues"] = [g._span(offset, p["scope_if"])]
    if p["operation"] in {"apply_permits", "heed_closures"} and p.get("components"):
        row["review_fields"] = sorted(set(row.get("review_fields", [])) | {"coordinated_objects"})
    if p["operation"] in {"submit_entry_choice", "apply_permits", "keep_off_street"}:
        row["step"] = None


def _within_pair(x, y):
    return choices._inside(x, y) or choices._inside(y, x)


def _hold_old(row):
    # 旧 U 的冲突、时效、角色和支持位置不可覆盖。旧 A 也保留可复核的动宾。
    if row["kind"] == "A":
        g._hold(row, "action_link", {"A"})
        row["review_fields"] = sorted(set(row.get("review_fields", [])) | {"action_link"})
        row["review_basis"] = "machine_form"


def _fold(rows, scope, why, parent, *, object_only=False, nested=False):
    """只在原动词与受事都可解释时撤销一个重复提名。多解、方向冲突或独立支持保留复读。"""
    if not scope:
        return
    spans = [parent.get(k) for k in ("obj", "purpose_span", "referent_span", "examples_span")]
    spans.extend(parent.get("condition_cues", []))
    found = []
    for r in rows:
        if (r is parent or r["kind"] not in {"A", "U"} or r.get("operation")
                or r.get("prior") == "S" or r.get("reader_confirmed")
                or (r["kind"] == "U" and r.get("possible", ["A"]) != ["A"])):
            continue
        verb, obj = r.get("verb"), r.get("obj")
        if nested:
            match = (verb and obj and verb[0] == scope[0] and _within_pair(verb, scope)
                     and _within_pair(obj, parent["obj"]) and r["core"] == parent["core"])
        elif verb:
            match = not object_only and choices._inside(verb, scope)
        else:
            match = choices._inside(r.get("candidate_span"), scope)
        if match:
            found.append(r)
    for r in found:
        # 模板保留的待复读理由需区别对待。另有截止日期或出处争议，不能只凭位置消除。
        if r["rule"] not in {"A.link", "A.general", "R.locate", "R.weak_A", "U.action_link"}:
            continue
        if (r["rule"] == "U.action_link" and
                (r.get("review_basis") != "machine_link" or r.get("verb_candidates"))):
            continue
        obj = r.get("obj")
        explained = (not obj or any(choices._inside(obj, s) for s in spans)
                     or (nested and _within_pair(obj, parent["obj"])))
        notes = set(r.get("review_fields", []))
        if r["rule"] == "U.action_link":
            notes.discard("action_link")
        conflicting = any(r.get(k) for k in ("support", "risks", "alternatives", "date_pending", "entries"))
        if (len(found) != 1 or parent["kind"] != "A" or conflicting or notes or not explained
                or r["direction"] != parent["direction"]):
            _hold_old(r)
            continue
        revision._exclude(r, why)
        for f in ("review_fields", "review_basis", "verb_candidates", "directive_candidates", "part_only_candidates"):
            r.pop(f, None)
        r.update(core=None, obj=None, verb=None, frame="", patterns=[], scope_source=scope)


def review(text, sentence, offset, rows):
    choices.review(text, sentence, offset, rows)
    for row in rows:
        op = row.get("operation")
        if row["kind"] not in {"A", "U"}:
            continue
        if op in {"photograph_damage", "apply_permits"}:
            _fold(rows, row["verb"], "embedded_task", row, nested=True)
        if op == "photograph_damage" and (m := _DOC.fullmatch(sentence)):
            _fold(rows, g._span(offset, m.span("n")), "embedded_noun", row)
        if op == "consult_insurer" and (m := _CONSULT.fullmatch(sentence)):
            _fold(rows, g._span(offset, m.span("inner")), "discussion_only", row)
        if op == "heed_evacuation" and (m := _CALL.fullmatch(sentence)):
            _fold(rows, g._span(offset, m.span("if")), "condition_only", row)
        if op in {"test_soil", "wet_cleaning"}:
            _fold(rows, row["verb"], "embedded_task", row)
        if op == "arrange_water_test" or (op == "close_windows" and protection._AIR.fullmatch(sentence)):
            _fold(rows, row["obj"], "embedded_object", row)
        if op == "hire_debris" and (m := _HIRE.fullmatch(sentence)):
            if m["inner"]:
                _fold(rows, g._span(offset, m.span("if")), "condition_only", row)
            _fold(rows, row["obj"], "embedded_object", row, object_only=True)
