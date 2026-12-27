"""比较同一正文上的两套程序。只用肯定提名的主区间，不把位置重叠推定为语义相同。"""


def positive_spans(output):
    return [(r["start"], r["end"]) for r in output["trail"] if r["kind"] in ("candidate", "A", "S")]


def overlap_pairs(left, right):
    """求交叠区间的一对一最大配对，返回原下标。相切、重复和嵌套区间分别处理。"""
    for span in [*left, *right]:
        if len(span) != 2 or any(type(x) is not int for x in span) or not 0 <= span[0] < span[1]:
            raise ValueError("无效的半开区间")
    # 左区间按最早结束处理。可配的右区间中，优先消耗最早结束者。
    # 若最优解把它留给后一个左区间，可交换对应边而不减少匹配数。
    available = sorted(range(len(right)), key=lambda j: (right[j][1], right[j][0], j))
    result = []
    for i in sorted(range(len(left)), key=lambda i: (left[i][1], left[i][0], i)):
        a, b = left[i]
        for k, j in enumerate(available):
            c, d = right[j]
            if a < d and c < b:
                result.append((i, j))
                available.pop(k)
                break
    return sorted(result)


def compare_outputs(before, after):
    """两个结果必须来自相同正文。篇级转换与最小位置的配对程度独立返回。"""
    a, b = positive_spans(before), positive_spans(after)
    pairs = overlap_pairs(a, b)
    count = len(pairs)
    if not a or not b:
        relation = "no_joint_nomination"
    elif count == len(a) == len(b):
        relation = "full"
    else:
        relation = "partial" if count else "disjoint"
    result = {
        "versions": [before["version"], after["version"]],
        "article": {
            "status": [before["status"], after["status"]],
            "status_changed": before["status"] != after["status"],
            "nomination_changed": bool(a) != bool(b),
        },
        "evidence": {
            "mentions": [len(a), len(b)], "matched": count,
            "unmatched": [len(a) - count, len(b) - count],
            "overlap": relation, "same_spans": sorted(a) == sorted(b),
            "machine_steps": [before["n_steps"], after["n_steps"]],
        },
    }
    versions = set(result["versions"])
    scoped = {"R11-E.3", "R11-E.3.1", "R11-E.3.2", "R11-E.3.3"}
    if versions & scoped and versions <= scoped | {"R11-E.2"}:
        from .measures import compare_scopes
        result["by_scope"] = compare_scopes(before["trail"], after["trail"])
    return result
