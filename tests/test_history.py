"""检查历史词表的完整性、字段范围和版本差异。"""

import json
import re
import unittest
from unittest.mock import patch

from history.snapshot import INDEX, ROOT, compare, restore


class HistoryTests(unittest.TestCase):
    def test_checkpoints(self):
        files = {entry["file"] for entry in INDEX.values()} - {None}
        self.assertEqual(files, {f.name for f in (ROOT / "versions").iterdir() if f.suffix == ".json"})
        self.assertEqual((len(INDEX), len(files)), (24, 18))
        for name, info in INDEX.items():
            with self.subTest(version=name):
                state = restore(name)
                counts = {group: len(rows) for group, rows in state.items()}
                if "rules" in state:
                    counts["concepts"] = len({r["concept_id"] for r in state["rules"].values()})
                    self.check_pairs(state["rules"])
                else:
                    self.check_templates(state)
                self.assertEqual(counts, info["counts"])
                self.assertNotRegex(json.dumps(state), r"@|https?://|[0-9a-f]{32,}")

    def check_pairs(self, rows):
        required = {"concept_id", "theme", "actor", "polarity", "action", "object", "verbs", "objects"}
        for key, item in rows.items():
            self.assertRegex(key, r"^RX-[A-Z]\d{3}$")
            self.assertRegex(item["concept_id"], r"^AC-\d+$")
            self.assertEqual(set(item) - {"pairs"}, required)
            for pair in item.get("pairs", []):
                self.assertEqual(set(pair), {"verbs", "objects"})

    def check_templates(self, state):
        self.assertEqual(set(state), {"cores", "patterns", "frames"})
        for key, item in state["cores"].items():
            self.assertRegex(key, r"^K-(R\d\d|PUB\d)-\d\d$")
            self.assertEqual(set(item) - {"act", "object", "object_cue"},
                             {"type", "audience", "label_en", "label_zh"})
            if "object_cue" in item:
                re.compile(item["object_cue"])
        allowed = {"never_count", "needs_rebuild_context", "direction", "code_status",
                   "pattern_status", "route", "verb_polarity"}
        required = {"verbs", "nominals", "anchors", "co_anchors", "exclude", "polarity", "weak_verb"}
        for key, item in state["patterns"].items():
            core, pid = key.split("/")
            self.assertIn(core, state["cores"])
            self.assertRegex(pid, "^[a-z0-9_]+$")
            self.assertEqual(set(item) - allowed, required)
            self.assertIsInstance(item["weak_verb"], bool)
        for key, item in state["frames"].items():
            self.assertRegex(key, r"^F\d{3}$")
            self.assertIn(item["core_id"], state["cores"])
            self.assertEqual(set(item), {"core_id", "act", "object", "expressions", "target_regex"})
            re.compile(item["target_regex"])

    def test_version_deltas(self):
        for old, new in (("R05", "R07.1"), ("R07.2", "R07.6"), ("R09", "R09.1")):
            self.assertEqual(restore(old), restore(new))
        delta = compare(restore("R10.0"), restore("R10.1"))
        changed = delta["patterns"]["modified_fields"]
        self.assertEqual(len(changed), 715)
        self.assertTrue(all(v == ["route"] for v in changed.values()))
        delta = compare(restore("R10.3"), restore("R10.4"))
        self.assertEqual(delta["cores"]["modified_fields"], {"K-R08-08": ["object_cue"]})
        self.assertEqual(delta["frames"]["added"], [f"F{n}" for n in range(156, 171)])
        with self.assertRaises(ValueError):
            compare(restore("R07.6"), restore("R08"))

    def test_integrity_errors(self):
        for change in ({"base": "R00"}, {"sha256": "0" * 64}, {"file": "../R00.json"}):
            with patch.dict(INDEX["R00"], change), self.assertRaises(ValueError):
                restore("R01")
