"""只核历史快照结构和无语义符号的匹配行为。"""

import json
import re
import unittest
from pathlib import Path
from unittest.mock import patch

from actiondict import legacy
from actiondict.legacy import _matcher


class LegacySnapshots(unittest.TestCase):
    def test_formal_rules(self):
        concepts = []
        for name, count in (("rules_v2.json", 339), ("rules_v3.json", 416)):
            path = Path(legacy.__file__).with_name(name)
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(set(data), {"rules", "gap_metric", "max_words_between"})
            self.assertEqual((data["gap_metric"], data["max_words_between"]), ("start", 9))
            rules = data["rules"]
            self.assertEqual(len(rules), count)
            self.assertEqual(len(legacy._compile(name)), count)
            ids = {row["rule_id"] for row in rules}
            self.assertEqual(len(ids), count)
            parents = {row["concept_id"] for row in rules}
            self.assertEqual(len(parents), 339)
            self.assertTrue(parents <= ids)
            concepts.append(parents)
            for row in rules:
                self.assertEqual(set(row), {"rule_id", "concept_id", "action_regex", "object_regex"})
                self.assertRegex(row["rule_id"], r"^V[0-9]+_[A-Za-z0-9_]+$")
                self.assertTrue(row["action_regex"] and row["object_regex"])
        self.assertEqual(concepts[0], concepts[1])

    def test_september_archive(self):
        root = Path(legacy.__file__).parent
        history = json.loads((root / "archive/loops.json").read_text(encoding="utf-8"))
        self.assertEqual(history["base"], "rules_v2.json")
        base = json.loads((root / history["base"]).read_text(encoding="utf-8"))
        rules = {r["rule_id"]: r for r in base["rules"]}
        self.assertEqual([s["loop"] for s in history["snapshots"]], list(range(5)))
        for step in history["snapshots"]:
            replacements, additions = step["replace"], step["append"]
            self.assertEqual(len(replacements), 26 if step["loop"] == 2 else 0)
            self.assertEqual(len(additions), 3 if step["loop"] == 3 else 0)
            if replacements:
                for key, expected in (("action_regex", 25), ("object_regex", 19)):
                    self.assertEqual(sum(r[key] != rules[r["rule_id"]][key] for r in replacements), expected)
            for row in replacements + additions:
                self.assertEqual(set(row), set(base["rules"][0]))
                self.assertEqual(row["rule_id"] in rules, row in replacements)
                self.assertEqual(row["rule_id"], row["concept_id"])
                re.compile(row["action_regex"])
                re.compile(row["object_regex"])
                rules[row["rule_id"]] = row
            self.assertEqual(len(rules), step["n_rules"])
            self.assertEqual(len(rules), 339 if step["loop"] < 3 else 342)

    def test_no_input(self):
        for version in ("V2", "V3-A", "V3-B"):
            self.assertEqual(legacy.analyze("", version), {
                "status": "No", "primary": 0, "n_actions": 0, "n_steps": None, "trail": [],
            })
        with self.assertRaises(ValueError):
            legacy.analyze("", "X")
        with self.assertRaises(TypeError):
            legacy.analyze(None)


class LegacyMechanics(unittest.TestCase):
    def run_symbols(self, value, version):
        # 用三个无语义的占位符隔离词法规则，单测首词计距、分句和位置还原。
        rules = (("R", "C", re.compile("111"), re.compile("222"), 9),)
        with patch.object(legacy, "_compile", return_value=rules), patch.object(
            _matcher, "_gate", side_effect=lambda seg: "g" if "+" in seg else None
        ):
            return legacy.analyze(value, version)["trail"]

    def test_cross_segment_and_offsets(self):
        value = "  + *** 222.   111 ****"
        self.assertFalse(self.run_symbols(value, "V2"))
        for version in ("V3-A", "V3-B"):
            self.assertEqual(self.run_symbols(value, version), [{
                "kind": "candidate", "core": "C", "rule": "R", "gate": "cross_clause:g",
                "gap": 0, "start": value.index("222"), "end": value.index("111") + 3,
            }])
            self.assertFalse(self.run_symbols(value.replace(".", "\n"), version))
            self.assertFalse(self.run_symbols(value.replace(".", ". *."), version))

    def test_inheritance_is_local_to_a(self):
        value = "+******. 111 222."
        self.assertEqual(self.run_symbols(value, "V3-A")[0]["gate"], "inherit_prev:g")
        self.assertFalse(self.run_symbols(value, "V3-B"))
        self.assertFalse(self.run_symbols(value.replace(".", "\n"), "V3-A"))
        self.assertFalse(self.run_symbols("+******. ********. 111 222.", "V3-A"))

    def test_gap_and_deduplication(self):
        for gap in (0, 9, 10):
            trail = self.run_symbols("+ 111 " + "0, " * gap + "222", "V2")
            self.assertEqual([h["gap"] for h in trail], [gap] if gap <= 9 else [])
        refs = [
            {"start": 2, "end": 7, "rule": "A"},
            {"start": 0, "end": 7, "rule": "B"},
            {"start": 0, "end": 7, "rule": "A"},
            {"start": 7, "end": 9, "rule": "C"},
        ]
        self.assertEqual([r["rule"] for r in _matcher._dedupe(refs)], ["A", "C"])


if __name__ == "__main__":
    unittest.main()
