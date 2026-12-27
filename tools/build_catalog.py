"""从识别器实际读取的规则生成可读词表。按完整编号连接来源，防止同核心串项。"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "dictionary"
MODERN = ROOT / "actiondict" / "modern"
HEADER = "core topic name english rule kind triggers objects context exclude route source_review priority source_keys".split()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read_table(name):
    with (DATA / name).open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    for row in rows:
        require(None not in row and all(isinstance(v, str) for v in row.values()), name)
        require(all(not v.lstrip().startswith(("=", "+", "-", "@")) for v in row.values()), name)
        if "url" in row:
            url = urlsplit(row["url"])
            require(url.scheme == "https" and url.hostname and not url.username and not url.query, name)
    return rows


def keyed(rows, field):
    result = {r[field]: r for r in rows}
    require(len(result) == len(rows) and "" not in result, f"缺失或重复编号 {field}")
    return result


def load(name):
    return json.loads((MODERN / name).read_text(encoding="utf-8"))


def items():
    for c in load("lexicon.json")["cores"]:
        for p in c["patterns"]:
            yield (c["core_id"], p["id"], "模板",
                   " / ".join(p["verbs"] + ["[名词] " + n for n in p["nominals"]]),
                   " / ".join(p["anchors"]),
                   " 且 ".join("(" + " / ".join(g) + ")" for g in p["co_anchors"]),
                   " / ".join(p["exclude"]), p["route"])
        for f in c["frames"]:
            yield (c["core_id"], f["frame_id"], "动宾框", " / ".join(f["expressions"]),
                   f["object"], f["target_regex"], "", f["use"])
    for d in load("supplements.json"):
        yield (d["core"], d["code"], "补充", d["act"], d["object"], d["regex"], "", "review_only")


def catalog():
    cores = keyed(read_table("cores.csv"), "core")
    labels = keyed(read_table("annotations.csv"), "rule")
    sources = keyed(read_table("core_sources.csv"), "eid")
    extra = keyed(read_table("rule_sources.csv"), "key")
    require({r["core_id"] for r in sources.values()} == set(cores), "核心来源缺失或无法映射")
    links = {k: [] for k in labels}
    for k, r in extra.items():
        for code in r["rules"].split():
            require(code in links and k not in links[code], "补充定位有重复或未知编号")
            links[code].append(k)

    by_rule = {}
    for core, code, kind, triggers, objects, context, exclude, route in items():
        require(code not in by_rule and core in cores, "重复规则或未知核心")
        c = cores[core]
        by_rule[code] = dict(core=core, topic=c["topic"], name=c["name"], english=c["english"],
                             rule=code, kind=kind, triggers=triggers, objects=objects,
                             context=context, exclude=exclude, route=route,
                             source_review=labels[code]["source_review"], priority=labels[code]["priority"],
                             source_keys=" ".join(links[code]))
    require(by_rule.keys() == labels.keys(), "规则与注释表不一致")
    require({r["core"] for r in by_rule.values()} == set(cores), "核心表与规则表不一致")
    rules = [by_rule[k] for k in labels]
    return dict(rules=rules, cores=cores, sources=list(sources.values()), extra=extra)


def output(data):
    f = io.StringIO(newline="")
    writer = csv.DictWriter(f, fieldnames=HEADER, lineterminator="\n")
    writer.writeheader()
    for row in data["rules"]:
        require(all(not v.lstrip().startswith(("=", "+", "-", "@")) for v in row.values()), "不安全的表格字段")
        writer.writerow(row)
    yield DATA / "rules.csv", f.getvalue()
    template = ROOT / "review" / "template.html"
    if template.exists():
        content = template.read_text(encoding="utf-8")
        require(content.count("{{CATALOG}}") == 1, "页面模板插槽有误")
        payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
        digest = hashlib.sha256(payload.encode()).hexdigest()
        yield ROOT / "review.html", content.replace("{{CATALOG}}", payload).replace("{{DIGEST}}", digest)


def build(check=False):
    data = catalog()
    for path, content in output(data):
        if check:
            require(path.is_file() and path.read_bytes() == content.encode(), f"{path.name} 需要重新生成")
        else:
            require(not path.is_symlink(), "不能通过符号链接写出")
            path.write_bytes(content.encode("utf-8"))
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="只校验，不写入文件")
    args = parser.parse_args()
    d = build(args.check)
    print("OK", len(d["rules"]), "rules /", len(d["cores"]), "cores")
