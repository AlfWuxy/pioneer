"""按证据分别汇总不同受众。一条未决只影响可能被它改变的列。"""
from collections import Counter

from .comparison import overlap_pairs

SCOPES = {
    "explicit": {"A"},
    "service": {"S"},
    "public": {"P"},
    "resident": {"A", "S"},
    "any": {"A", "S", "P"},
    "resident_without_deadline_only": {"A", "S"},
}


def deadline_only(row):
    """只看仍在使用的入口。归属待核的日期不算入口。"""
    return row["kind"] == "S" and {e[0] for e in row["entries"]} == {"deadline"}


def possible(row):
    """E.2 的 U 原本只送居民复读。能识别的服务未决另列，旧路由不追认公众提名。"""
    if row["kind"] != "U":
        return set()
    if "possible" in row:
        return set(row["possible"])
    if row.get("prior") == "S" or row.get("rule", "").startswith("S."):
        return {"S"}
    return {"A"}


def selected(row, scope):
    if scope == "resident_without_deadline_only" and deadline_only(row):
        return False
    if row["kind"] in SCOPES[scope]:
        return True
    # 明确给读者的指引，只有居民和公众之分待核。
    return scope == "any" and row["kind"] == "U" and row.get("reader_confirmed") is True


def decision(rows, scope):
    if any(selected(r, scope) for r in rows):
        return "Yes"
    for r in rows:
        maybe = possible(r) & SCOPES[scope]
        if scope == "resident_without_deadline_only" and maybe == {"S"}:
            # 唯一入口确定为期限，效力即使后来确认也不会进入该列。
            kinds = {e[0] for e in r.get("entries", [])}
            if (kinds == {"deadline"} and not r.get("date_pending")
                    and set(r.get("risks", [])) <= {"expiry_possible", "state_past", "state_uncertain"}):
                continue
        if maybe:
            return "Check"
    return "No"


def summarize(rows, baseline):
    labels = {key: decision(rows, key) for key in SCOPES}
    resident = [r for r in rows if selected(r, "resident")]
    for r in rows:
        if r["kind"] == "U":
            allowed = possible(r)
            if not allowed or not allowed <= SCOPES["any"]:
                raise ValueError("未决去向无效")
            if r.get("reader_confirmed") and allowed != {"A", "P"}:
                raise ValueError("只有已确定面向读者的行动才能单列受众争议")
    return dict(
        status=labels["resident"], primary=int(labels["resident"] == "Yes"),
        explicit=int(labels["explicit"] == "Yes"), service=int(labels["service"] == "Yes"),
        public=int(labels["public"] == "Yes"), any_guidance=int(labels["any"] == "Yes"),
        decisions=labels, uncertain=int(any(r["kind"] == "U" for r in rows)),
        n_actions=len(resident), n_steps=None if any(not r.get("step") for r in resident)
        else len({r["step"] for r in resident}),
        pending_details=sum(bool(r.get("review_fields")) for r in rows),
        e2_status=baseline["status"], trail=rows,
    )


def compare_scopes(left, right):
    """同篇逐列比较。完全相同的坐标独立计数，避免混用两套配对目标。"""
    result = {}
    for key in SCOPES:
        a, b = [[(r["start"], r["end"]) for r in rows if selected(r, key)] for rows in (left, right)]
        n = len(overlap_pairs(a, b))
        exact = sum((Counter(a) & Counter(b)).values())
        if not a or not b:
            relation = "no_joint_nomination"
        elif len(a) == len(b) == exact:
            relation = "identical"
        elif len(a) == len(b) == n:
            relation = "full_overlap"
        else:
            relation = "partial" if n else "disjoint"
        result[key] = dict(status=[decision(left, key), decision(right, key)],
                           mentions=[len(a), len(b)], exact_pairs=exact, intersecting_pairs=n,
                           relation=relation)
    return result
