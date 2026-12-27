"""R11-E.3.1。修正证据关系、时态、方向及地点来源，保留 E.3 的独立调用。"""
import re

from . import guidance as g, links, options
from .modern import _entry


def candidates(sentence):
    return options.proposals(sentence, g._proposals(sentence))


def annotate(row, p, offset, old):
    if p.get("window"):
        mode, x, y = p["window"]
        row["window_kind"] = mode
        row["window_span"] = [offset + x, offset + y]
        # 星期与随后日历日属于同一日期。保留整段时限，不能把星期另算作条件。
        conditions = []
        span = row["window_span"][:]
        for cue in row.get("condition_cues", []):
            if links._overlap(cue, span):
                span = [min(cue[0], span[0]), max(cue[1], span[1])]
            else:
                conditions.append(cue)
        row["condition_cues"] = sorted(conditions + [span])
        if row["kind"] == "A" and old and old.get("prior") == "S":
            # 有申请动作。旧服务的日期疑点留在 e2，不虚构另一服务。
            row["step"] = None
    if p.get("entry") and row["kind"] == "S" and old and old.get("date_pending"):
        mode, x, y = p["entry"]
        new = (mode, x + offset, y + offset)
        if mode == "time" and not any(links._overlap(new[1:], v[1:]) for v in old["date_pending"]):
            # 只有能逐一定位的旧日期有争议。新明示的服务时段与旧日期独立。
            dates = {tuple(v) for v in row.get("date_pending", [])}
            row["date_pending"] = [list(v) for v in sorted(dates - {new})]
            row["entries"] = [list(v) for v in sorted({tuple(v) for v in row["entries"]} | {new})]
            row["access"] = "|".join(sorted({v[0] for v in row["entries"]}))


_ZONE = re.compile(r"\bevacuation (?:order|warning) (?:level \d+ )?zones?\b", re.I)
_PAST = re.compile(
    r"\b(?:they|we|organizations?|partners?|volunteers?|shelters?) (?:have |had )?"
    r"(?:adopted|took in|transported|transferred|rescued) [^;.!?]*?\b(?:animals?|pets?|dogs?|cats?) "
    r"from [^;.!?]*?\b(?:care cent(?:er|re)s?|shelters?|facilities)\b", re.I)
_SHARED_NEG = re.compile(
    r"^\s*(?:please\s+)?(?P<neg>do not|don.t|never)\s+(?:drink|use|eat|consume|cook|taste)\s+or\s+"
    r"(?P<verb>use|drink|eat|consume|cook|taste)\s+(?:the |tap |contaminated |exposed )*(?:water|food)\b", re.I)
_ADVISORY = re.compile(
    r"^\s*(?:please\s+)?(?P<verb>use|drink)\s+(?:commercially\s+)?bottled water\s+"
    r"during\s+(?:a\s+)?do not (?:use|drink)(?: water)? advisory\b", re.I)


def _providers(s):
    return {m[0].lower() for m in re.finditer(_entry._PROVIDERS, s, re.I)}


def _cross_program(text, row):
    a, b = row["clause"]
    here = _providers(text[a:b])
    if not here:
        return False
    return any((other and here.isdisjoint(other)) for other in
               (_providers(text[x:y]) for x, y in row["support"]))


def _within(pattern, s, start, end):
    return any(m.start() <= start < end <= m.end() for m in pattern.finditer(s))


def _exclude(row, why):
    row.update(kind="X", rule="X." + why, step=None)
    for field in ("possible", "reader_confirmed", "deadline_only"):
        row.pop(field, None)


def review(text, sentence, offset, rows):
    shared, advisory = _SHARED_NEG.match(sentence), _ADVISORY.match(sentence)
    for row in rows:
        left, right = row["start"] - offset, row["end"] - offset
        if row["kind"] == "S":
            if _within(_PAST, sentence, left, right):
                _exclude(row, "past_transfer")
                row.update(entries=[], access="")
            elif _cross_program(text, row):
                g._hold(row, "provider_change", {"S"})
                row["risks"] = sorted(set(row["risks"]) | {"provider_change"})
            continue
        if row["kind"] not in {"A", "P", "U"}:
            continue
        if row.get("core") == "K-PUB2-01" and _within(options._EVENT_NAME, sentence, left, right):
            _exclude(row, "event_name")
            continue
        if row.get("core") == "K-R01-01" and _within(_ZONE, sentence, left, right):
            _exclude(row, "zone_name")
            continue
        if not row.get("verb"):
            continue
        for m, direction in ((shared, "avoid"), (advisory, "do")):
            if m and row["verb"] == g._span(offset, m.span("verb")) and row["direction"] != direction:
                row.update(direction=direction, step=None, scope_source=g._span(offset, m.span()))
