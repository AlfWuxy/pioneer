"""核对讨论表、操作索引及公开来源。离线检查只验证可追溯性。"""
import csv
from collections import Counter
from pathlib import Path
import re
import unittest

from actiondict.guidance import PUBLIC
from actiondict.relations import _RULES

ROOT = Path(__file__).resolve().parents[1]


def read_rows(name):
    with (ROOT / "dictionary" / name).open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


class DecisionIndexTests(unittest.TestCase):
    def test_each_priority_once(self):
        catalog = {r["rule"]: r for r in read_rows("rules.csv") if r["priority"]}
        cores = {r["eid"]: r for r in read_rows("core_sources.csv")}
        notes = {r["key"]: r for r in read_rows("rule_sources.csv")}
        lines = (ROOT / "docs/priority.md").read_text(encoding="utf-8").splitlines()
        records = [row.split("|")[1:-1] for row in lines if row.startswith("| `")]
        seen = []
        choices = Counter()
        for parts in records:
            rule, choice, reason, limit, links = [s.strip() for s in parts]
            code = rule.strip("`")
            seen.append(code)
            choices[choice] += 1
            original = catalog[code]
            self.assertEqual(original["priority"] == "改类", choice == "拆分", code)
            self.assertTrue(reason and limit, code)
            refs = re.findall(r"\[([ES][\d-]+)\]\(<([^>]+)>\)", links)
            self.assertTrue(refs, code)
            self.assertEqual(len(refs), len({key for key, url in refs}), code)
            self.assertEqual({key for key, url in refs if key in notes},
                             set(original["source_keys"].split()), code)
            # 概念表可按具体语境选取。补充表必须链接到完整规则号。
            for key, url in refs:
                if key in notes:
                    self.assertIn(code, notes[key]["rules"].split(), code)
                    source = notes[key]
                else:
                    source = cores[key]
                    self.assertEqual(source["core_id"], original["core"], code)
                self.assertEqual(url, source["url"], code)
        self.assertCountEqual(seen, list(catalog))
        self.assertEqual(choices, {"拆分": 3, "局部核对": 15, "复读": 37})

    def test_operations_have_register_entries(self):
        text = (ROOT / "docs/guidance.md").read_text(encoding="utf-8")
        register = text.split("## Operation register\n")[1].split("\n## ")[0]
        keys = [rule.key for rule in _RULES] + list(PUBLIC.values())
        keys.extend(["claim", "utility_claim", "shore_debris", "coastal_water",
                     "counseling", "pet_pickup", "find_volunteering"])
        self.assertCountEqual(re.findall(r"`([a-z_]+)`", register), keys)
        identifiers = {r["eid"] for r in read_rows("core_sources.csv")}
        identifiers.update(r["key"] for r in read_rows("rule_sources.csv"))
        for source in re.findall(r"\b(?:E\d\d-\d\d\d|S\d\d)\b", register):
            self.assertIn(source, identifiers)
