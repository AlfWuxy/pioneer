"""一次分析一篇英文正文。篇级提名、证据位置和人工结论分别处理。"""
from . import legacy, modern
from .comparison import compare_outputs, positive_spans

VERSIONS = ("V2", "V3-A", "V3-B", "R10", "R11", "R11-E.1", "R11-E.2", "R11-E.3", "R11-E.3.1", "R11-E.3.2", "R11-E.3.3", "R11-E.3.4", "R11-E.3.5", "R11-E.3.6", "R11-E.3.7", "R11-E.3.8")
SCOPED_VERSIONS = frozenset(v for v in VERSIONS if v == "R11-E.3" or v.startswith("R11-E.3."))
DEFAULT = "R11-E.1"


def analyze(text, version=DEFAULT):
    """传入未经删改的正文。保留原始 Unicode 位置和版本号。"""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("正文须为非空字符串")
    if version not in VERSIONS:
        raise ValueError("未知版本")
    if version == "R11-E.3.8":
        from . import contact, guidance
        return {"version": version, **guidance.analyze(text, revision=contact)}
    if version == "R11-E.3.7":
        from . import access, guidance
        return {"version": version, **guidance.analyze(text, revision=access)}
    if version == "R11-E.3.6":
        from . import guidance, headings
        return {"version": version, **guidance.analyze(text, revision=headings)}
    if version == "R11-E.3.5":
        from . import focus, guidance
        return {"version": version, **guidance.analyze(text, revision=focus)}
    if version == "R11-E.3.4":
        from . import choices, guidance
        return {"version": version, **guidance.analyze(text, revision=choices)}
    if version == "R11-E.3.3":
        from . import grounding, guidance
        return {"version": version, **guidance.analyze(text, revision=grounding)}
    if version == "R11-E.3.2":
        from . import evidence, guidance
        return {"version": version, **guidance.analyze(text, revision=evidence)}
    if version == "R11-E.3.1":
        from . import guidance, revision
        return {"version": version, **guidance.analyze(text, revision=revision)}
    if version == "R11-E.3":
        from . import guidance
        return {"version": version, **guidance.analyze(text)}
    if version == "R11-E.2":
        from . import boundaries
        return {"version": version, **boundaries.analyze(text)}
    engine = legacy if version in {"V2", "V3-A", "V3-B"} else modern
    return {"version": version, **engine.analyze(text, version)}


def compare(text, before, after):
    """始终使用同一输入。左、右版本独立运行。"""
    return compare_outputs(analyze(text, before), analyze(text, after))
