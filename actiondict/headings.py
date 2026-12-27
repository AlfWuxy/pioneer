"""E.3.6。把孤立栏目、志愿意向登记、接收机会通知分别处理。"""
import re

from . import choices, focus, guidance as g, invitation, participation as part, revision
from .focus import annotate, links, mixed_public, options, tie_roles


# 只忽略排版符号。不能去掉 please、now、否定、受事或所给办法。
_LEAD = re.compile(r"""^\s*(?:[-•*–—“"'‘]\s*|\d+[.)]\s*)*""")
_TITLE = re.compile(r"volunteer (?:interest (?:form|list)|registration form)"
                    r"(?: for (?-i:[A-Z][\w’'-]*(?: [A-Z][\w’'-]*)*))?\.?", re.I)


def label(s):
    if "\n" in s or "\r" in s:
        return False
    # 仅在这个布尔判断内折叠空白，原文、位置、动词和条件始终用原始字符。
    bare = " ".join(_LEAD.sub("", s).split())
    terms = [token.strip(" *“”‘’\"':") for token in re.split(r"[/|&]", bare)]
    return all(t and (invitation.HEADING.fullmatch(t) or _TITLE.fullmatch(t)) for t in terms)


_END = r"\s*[.!]?\s*$"
_IF = r"(?:(?P<if>if you are interested in (?:joining us|volunteering)),?\s+(?:please\s+)?)?"
_LIST = re.compile(part._START + _IF + r"(?P<v>add) (?P<o>your name to (?:our|the) (?P<list>"
                   r"(?:(?:wild)?fire relief |recovery )?volunteer interest list))" + _END, re.I)
_FORM = re.compile(part._START + _IF + r"(?P<v>complete|fill out|submit) (?:the |our |this )?"
                   r"(?P<o>(?:online )?(?:advisory task force |(?:wild)?fire relief |recovery )?"
                   r"volunteer interest form)(?: at (?P<site>" + invitation._SITE + r")| to get started)?" + _END, re.I)
_NOTICE = re.compile(part._START + r"(?P<v>sign up|register) to (?:regularly )?receive "
                     r"(?P<o>(?:(?:wild)?fire relief |recovery )?volunteer opportunities)"
                     r"(?: (?P<purpose>so we can (?:meet|support|serve) [^.!?;]+))?" + _END, re.I)
_RELIEF = re.compile(r"\b(?:wild)?fire relief\b", re.I)
_SIGNUP = re.compile(
    part._START + r"(?:(?:individuals and groups|groups and individuals|you|readers|volunteers) (?:can|may|should) |"
    r"(?P<use>use) (?P<form>this form) to )?(?P<v>sign up|register) to (?P<o>volunteer) "
    r"(?:(?P<via>through (?-i:[A-Z][\w-]*)) )?for (?P<purpose>(?:various )?"
    r"(?:(?:Eaton|Palisades|Los Angeles|LA) )?(?:wild)?fire (?:recovery|relief|emergency efforts))"
    r"(?: in (?:the )?(?:Greater )?Los Angeles(?: area)?)?"
    r"(?: with (?:verified )?partners through (?P<site>(?:the )?(?:[\w’'-]+ )+page on "
    r"(?:the )?(?:[\w.-]+ )+volunteer platform))?" + _END, re.I)


def _specific(s):
    if m := _SIGNUP.fullmatch(s):
        p = choices._act(m, "register_volunteer", part.SERVE)
        p["purpose"] = m.span("purpose")
        if m["form"]:
            p.update(route_verb=m.span("use"), route_target=m.span("form"))
        if m["via"]:
            p["method"] = m.span("via")
        if m["site"]:
            if m["form"]:
                p.update(information=[m.span("site")], review_fields=["channel_purpose"])
            else:
                p["route_target"] = m.span("site")
        yield p
    if m := _LIST.fullmatch(s) or _FORM.fullmatch(s):
        p = choices._act(m, "register_volunteer_interest", part.SERVE)
        if m["if"]:
            p["scope_if"] = m.span("if")
        if m.groupdict().get("list"):
            p["referent"] = m.span("list")
        if m.groupdict().get("site"):
            p["route_target"] = m.span("site")
        yield p
    if m := _NOTICE.fullmatch(s):
        p = choices._act(m, "subscribe_volunteer_notices", part.SERVE)
        if m["purpose"]:
            p["purpose"] = m.span("purpose")
        yield p


def candidates(s):
    extra = list(_specific(s))
    signup = next((p for p in extra if p["operation"] == "register_volunteer"), None)
    for role, old in focus.candidates(s):
        # 同一登记短语也可能命中旧志愿模板。仅替换同向、无争议且主位置一致的泛指。
        if (signup and role == "P" and old["operation"] == "volunteer" and old["core"] == part.SERVE
                and old["direction"] == "do" and (old["start"], old["end"]) == (signup["start"], signup["end"])
                and not any(old.get(k) for k in ("risk", "pending", "audience_pending", "review_fields", "obj"))):
            continue
        yield role, old
    for p in extra:
        if part._REVIEW.search(s) or part._PAST.search(s) or choices._REVOKED.search(s):
            p["risk"] = True
        yield "P", p


def _condition(rows, parent):
    # 旧动词仅出自意向前件，旧宾语仅出自新名单名。没有独立支持时才合并。
    limits = parent.get("condition_cues", [])
    if len(limits) != 1:
        return
    target = parent.get("referent_span", parent["obj"])
    related = [r for r in rows if r["kind"] == "U" and r["core"] == part.SERVE
               and choices._inside(r.get("verb"), limits[0]) and choices._inside(r.get("obj"), target)]
    if len(related) != 1:
        return
    r = related[0]
    if (r["rule"] != "U.public_link" or r.get("possible") != ["P"] or r["direction"] != parent["direction"]
            or r.get("prior") != "P" or any(r.get(k) for k in (
                "operation", "support", "risks", "entries", "date_pending", "alternatives", "review_fields"))):
        return
    revision._exclude(r, "condition_only")
    r.update(core=None, verb=None, obj=None, frame="", patterns=[], scope_source=limits[0][:])


def review(text, sentence, offset, rows):
    focus.review(text, sentence, offset, rows)
    for row in rows:
        if row["kind"] != "P":
            continue
        op = row.get("operation")
        if op == "register_volunteer" and row.get("purpose_span"):
            row["step"] = None
        elif op in {"donate", "volunteer"} and label(sentence):
            g._hold(row, "heading", {"P"})
        elif op in {"register_volunteer_interest", "subscribe_volunteer_notices"}:
            # 意向登记不代表到岗。通知订阅不等同于报名参加某一项工作。
            row["step"] = None
            # 同段其他事项或同一城市不能证明这一张表的用途。仅取该对象自带的火灾救助用途。
            source = _RELIEF.search(text, *row["obj"])
            if source:
                row["scope_source"] = list(source.span())
            else:
                g._hold(row, "participation_purpose", {"P"})
                row["review_fields"] = sorted(set(row.get("review_fields", [])) | {"participation_purpose"})
            if op == "register_volunteer_interest":
                # 即使用途仍待核，前件也不是另一条邀请。保留主项的复读及其完整条件。
                _condition(rows, row)
