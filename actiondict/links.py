"""E.3.1 使用同一组证据核对旧位置、撤回和受众冲突。"""
from copy import deepcopy

from . import guidance as g, measures


def _overlap(a, b):
    return bool(a and b and a[0] < b[1] and b[0] < a[1])


def relation(old, p, offset):
    """动词相同而受事分开，或同一对象有不同动词，都不能直接视为同一操作。"""
    main = [p["start"] + offset, p["end"] + offset]
    old_main = [old["start"], old["end"]]
    verb, obj = g._span(offset, p["verb"]), g._span(offset, p["obj"])
    v, o = old.get("verb"), old.get("obj")
    if (v and v == verb and o and p.get("operation") in {"fema_contact", "fire_debris_contact"}
            and o == g._span(offset, p.get("route_target"))):
        return "same"
    if (v and verb and not _overlap(v, verb)) or (o and obj and not _overlap(o, obj)):
        return ""
    if v and verb == v and ((o and obj == o) or main == old_main):
        return "same"
    if main == old_main and v == verb and o == obj:
        return "same"
    core = old.get("core")
    if (_overlap(v, verb) or main == old_main or
        (_overlap(main, old_main) and (core in {None, "OTHER", p["core"], p.get("related_core")}
                                       or _overlap(o, obj)))):
        return "possible"
    return ""


def bind(old, used, role, p, offset):
    """明确撤回须是同一行动。可能共指只发复读，保留此前反证的位置。"""
    main = [p["start"] + offset, p["end"] + offset]
    ignore = set(used)
    prior = []
    competing = []
    windows = []
    leading = []
    for i, row in enumerate(old):
        if (i not in used and p.get("lead_verb") and row["kind"] == role == "P"
                and row["core"] == p["core"] and row.get("verb") == g._span(offset, p["lead_verb"])
                and row["start"] <= main[0] < main[1] <= row["end"]):
            leading.append(i)
        link = relation(row, p, offset)
        if not link:
            ignore.add(i)
            continue
        labels = {row["rule"], row.get("prior_rule")}
        if row["kind"] in {"X", "U"} and labels & (g._RETRACTED | g._CONFLICT):
            if link == "same" and row["kind"] == "X" and labels & g._RETRACTED:
                return None, "exclude", []
            prior.append(i)
        if i in used:
            continue
        if (p.get("window") and row["kind"] == "U" and row.get("prior") == "S"
                and row.get("obj") and _overlap(row["obj"], g._span(offset, p["obj"]))):
            # 只有日期线索被同一个申请窗口完整解释时才合并。效力或归属可能改变办理权时仍复读。
            _, left, right = p["window"]
            pending = row.get("date_pending", [])
            risks = set(row.get("risks", []))
            if (not row.get("support") and not row.get("entries") and risks
                    and risks <= {"multiple_deadlines", "deadline_link", "time_link", "missing_entry"}
                    and all(_overlap([a, b], [offset + left, offset + right]) for k, a, b in pending)):
                windows.append(i)
            elif i not in prior:
                prior.append(i)
        if (row["kind"] in {"A", "P"} and role in {"A", "P"} and role != row["kind"]
                and (link == "same" or [row["start"], row["end"]] == main)):
            competing.append(i)
    idx = g._matching(old, ignore, *main, role, p)
    if idx is None and p.get("registration_role"):
        # 明确的捐助登记与旧泛指位置完全一致，才将未分受众的待查行接回该动作。
        generic = [i for i, row in enumerate(old) if i not in used and row["kind"] == "U"
                   and row["rule"] == "R.locate" and row["core"] == "OTHER"
                   and not any(row.get(k) for k in ("verb", "obj", "support", "patterns", "frame", "risks"))
                   and [row["start"], row["end"]] == main]
        if generic:
            idx = generic[0] if len(generic) == 1 else tuple(generic)
    if idx is None and len(leading) == 1:
        idx = leading[0]
    if idx is None and len(windows) == 1:
        idx = windows[0]
    if competing:
        if idx is not None:
            competing.extend(idx if isinstance(idx, tuple) else [idx])
        idx = tuple(sorted(set(competing))) if len(competing) > 1 else competing[0]
    # 可能共指而未能按旧模板定位时，将原提示和支持区间保留在原处。
    if idx is None and len(prior) == 1 and prior[0] not in used:
        i = prior[0]
        row = old[i]
        if row.get("prior") != "S" or role == "S":
            idx = i
    if prior:
        return idx, "review", prior
    if competing:
        return idx, "roles", []
    if isinstance(idx, int):
        row = old[idx]
        if (row["kind"] == role and role in {"A", "P"}
                and row.get("direction") in {"do", "avoid"} and row["direction"] != p["direction"]):
            return idx, "direction", []
    return idx, "", []


def retained_roles(row):
    if row["kind"] in {"A", "P", "S"}:
        return {row["kind"]}
    return measures.possible(row)


def reconcile(row, old, prior, decision):
    """仅当剩下的疑点是 A 与 P 的受众之分，才允许任何指引保留肯定。"""
    if not decision:
        return
    rows = prior + ([old] if old else [])
    support = {tuple(p) for record in [row, *rows] for p in record.get("support", [])}
    row["support"] = [list(p) for p in sorted(support)]
    possible = set().union(*(retained_roles(r) for r in [row, *rows]))
    if decision == "roles":
        if row["kind"] in {"A", "P"} and row["direction"] == old["direction"]:
            g._hold(row, "audience", {"A", "P"})
            row["reader_confirmed"] = True
        else:
            row["possible"] = sorted(possible)
            if row["direction"] != old["direction"]:
                g._hold(row, "direction_scope", possible)
                row["direction"] = "pending"
                row.pop("reader_confirmed", None)
    elif decision == "direction":
        g._hold(row, "direction_scope", possible)
        row["direction"] = "pending"
        row.pop("reader_confirmed", None)
    elif decision == "review":
        g._hold(row, "prior_scope", possible)
        row.pop("reader_confirmed", None)
    if old and old.get("review_fields"):
        row["review_fields"] = sorted(set(row.get("review_fields", [])) | set(old["review_fields"]))
    # 保留旧证据已有的明确待核日期。字段的存放与新证据互相独立。
    if old and old.get("date_pending") and row["kind"] == "U":
        row.setdefault("date_pending", deepcopy(old["date_pending"]))
