"""历史词典的正式规则路径。每条命中是候选位置，尚未归并为独立行动。"""

import json
import re
from functools import lru_cache
from pathlib import Path

from ._matcher import match


# 十一月两版使用相同的 416 条词法规则，区别在于前一句段的受众条件能否继承。
_MODES = {
    "V2": ("rules_v2.json", "V2"),
    "V3-A": ("rules_v3.json", "X3"),
    "V3-B": ("rules_v3.json", "X2"),
}


@lru_cache(maxsize=2)
def _compile(filename):
    data = json.loads(Path(__file__).with_name(filename).read_text(encoding="utf-8"))
    if data["gap_metric"] != "start" or data["max_words_between"] != 9:
        raise ValueError("Legacy snapshots require a first-token gap of at most nine words")
    return tuple(
        (
            row["rule_id"],
            row["concept_id"],
            re.compile(row["action_regex"]),
            re.compile(row["object_regex"]),
            data["max_words_between"],
        )
        for row in data["rules"]
    )


def analyze(text, version="V2"):
    """对一篇输入返回历史提名及 Unicode 码点区间，起点包含、终点不含。"""
    if not isinstance(text, str):
        raise TypeError("Expected text as a string")
    if version not in _MODES:
        raise ValueError("Expected V2, V3-A or V3-B")
    filename, mode = _MODES[version]
    hits = match(text, _compile(filename), mode)
    return {
        "status": "Yes" if hits else "No",
        "primary": int(bool(hits)),
        "n_actions": len(hits),
        "n_steps": None,
        "trail": hits,
    }
