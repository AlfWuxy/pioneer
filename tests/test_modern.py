"""仅检验词典结构、位置和版本分流。测试不使用新闻或判读题。"""

from collections import Counter
import json
from pathlib import Path
import re
import unittest
from unittest.mock import patch

from actiondict import modern


def _row(kind, index, **changes):
    # 用无语义符号和内部字段检验汇总，不调用规则为文字打分。
    row = dict(
        kind=kind,
        start=index,
        end=index + 1,
        clause_span=[index, index + 1],
        support=[],
        rule="r",
        frame="",
        pattern_ids=[],
        core_id="k",
        access_kind="",
        access={},
        verb_span=None,
        object_span=None,
        direction="do",
        actor="x",
        act="y",
        object="z",
        instance="",
        condition="",
        quote="△",
    )
    row.update(changes)
    return row


class DictionaryTests(unittest.TestCase):
    def test_rule_projection(self):
        folder = Path(modern.__file__).parent
        data = json.loads((folder / "lexicon.json").read_text(encoding="utf-8"))
        self.assertEqual(set(data), {"cores"})
        cores = data["cores"]
        patterns = [p for c in cores for p in c["patterns"]]
        frames = [f for c in cores for f in c["frames"]]
        for rows, field, size in [
            (cores, "core_id", 91),
            (patterns, "id", 1310),
            (frames, "frame_id", 170),
        ]:
            self.assertEqual(len(rows), size)
            self.assertEqual(len({r[field] for r in rows}), size)
        for c in cores:
            self.assertEqual(
                set(c), {"core_id", "act", "object", "object_cue", "type", "patterns", "frames"}
            )
            for p in c["patterns"]:
                self.assertTrue(p["id"].startswith(c["core_id"] + "/"))
                self.assertEqual(
                    set(p) - {"verb_polarity"},
                    {
                        "id",
                        "route",
                        "verbs",
                        "nominals",
                        "anchors",
                        "co_anchors",
                        "exclude",
                        "weak_verb",
                        "polarity",
                    },
                )
            for f in c["frames"]:
                self.assertEqual(
                    set(f), {"frame_id", "act", "object", "expressions", "target_regex", "use"}
                )
        self.assertEqual(
            Counter(p["route"] for p in patterns),
            {"review": 1118, "trace_only": 141, "candidate": 51},
        )
        self.assertEqual(
            Counter(f["use"] for f in frames),
            {"context_required": 123, "review": 41, "public_reference": 6},
        )
        _, lexicon = modern.review_context()
        self.assertEqual(set(lexicon.rules), {p["id"] for p in patterns})
        self.assertEqual(set(lexicon.frames_by_id), {f["frame_id"] for f in frames})

    def test_supplements(self):
        folder = Path(modern.__file__).parent
        rows = json.loads((folder / "supplements.json").read_text(encoding="utf-8"))
        engine, lexicon = modern.review_context()
        compiled = engine.load_more()
        self.assertEqual(len(compiled), len(rows))
        self.assertEqual([r[0] for r in compiled], [f"D{i:02d}" for i in range(1, 17)])
        for source, (code, core, _, _, pattern) in zip(rows, compiled):
            self.assertEqual(set(source), {"code", "core", "act", "object", "regex"})
            self.assertEqual(source["code"], code)
            self.assertIn(core, lexicon.core)
            self.assertEqual(set(pattern.groupindex), {"v", "o"})


class RuntimeTests(unittest.TestCase):
    def test_input_contract(self):
        for value in ("", " \n", None, 0, b""):
            with self.assertRaises(ValueError):
                modern.analyze(value)
            with self.assertRaises(ValueError):
                modern.review_extras(value)
        with self.assertRaises(ValueError):
            modern.analyze("□", version="unknown")

    def test_unicode_coordinates_and_no_echo(self):
        symbols = "  ◯ \n  🟧\n\n⭐"
        for version in ("R10", "R11", "R11-E.1"):
            with self.subTest(version=version):
                result = modern.analyze(symbols, version=version)
                spans = [(m["start"], m["end"]) for m in result["trail"]]
                self.assertEqual(spans, [(2, 3), (7, 8), (10, 11)])
                encoded = json.dumps(result, ensure_ascii=False)
                self.assertTrue(set("◯🟧⭐").isdisjoint(encoded))
                self.assertEqual(
                    set(result),
                    {
                        "status",
                        "primary",
                        "explicit",
                        "service",
                        "public",
                        "uncertain",
                        "n_actions",
                        "n_steps",
                        "trail",
                    },
                )

    def test_supplements_are_local_to_version(self):
        with patch.object(modern._r11, "supplements", return_value=[]) as extra:
            modern.analyze("△", "R11-E.1")
            extra.assert_not_called()
            modern.analyze("△", "R11")
            extra.assert_called_once()
            modern.analyze("△", "R11-E.1")
            extra.assert_called_once()

    def test_review_offsets_are_absolute(self):
        rules = (("D01", "k", "", "", re.compile("△")),)
        with patch.object(modern._r11, "load_more", return_value=rules):
            self.assertEqual(
                modern.review_extras("◯\n  △"),
                [{"start": 4, "end": 5, "code": "D01", "core": "k"}],
            )

    def test_presence_mentions_and_steps(self):
        rows = [
            _row("P", 0),
            _row("A", 1),
            _row("A", 2, act=" Y  "),
            _row("U", 3),
            _row("A", 4, direction="avoid"),
        ]
        result = modern._project("△" * len(rows), rows, "R11-E.1")
        self.assertEqual(result["status"], "Yes")
        self.assertEqual((result["primary"], result["public"], result["uncertain"]), (1, 1, 1))
        self.assertEqual((result["n_actions"], result["n_steps"]), (3, 2))
        self.assertEqual(
            [m.get("step") for m in result["trail"]], ["s001", "s002", "s002", None, "s003"]
        )

    def test_public_and_resources_are_separate(self):
        result = modern._project("△△", [_row("P", 0), _row("R0", 1)], "R11-E.1")
        self.assertEqual((result["status"], result["primary"], result["public"]), ("No", 0, 1))
        self.assertEqual((result["n_actions"], result["n_steps"]), (0, 0))

    def test_unlocated_service_is_review_only(self):
        result = modern._project("△", [_row("S", 0)], "R11-E.1")
        self.assertEqual((result["status"], result["primary"], result["service"]), ("Check", 0, 0))
        item = result["trail"][0]
        self.assertEqual((item["prior"], item["kind"]), ("S", "U"))
        self.assertIn("missing_entry", item["risks"])
        self.assertNotIn("step", item)

    def test_service_entry_must_be_inside_its_support(self):
        inspection = {
            "review": False,
            "access_kinds": ["deadline"],
            "positions": [["deadline", 1, 2]],
            "reasons": [],
        }
        with patch.object(modern._entry, "audit_entry", return_value=inspection):
            with self.assertRaises(ValueError):
                modern._project("△△", [_row("S", 0)], "R11-E.1")
            result = modern._project("△△", [_row("S", 0, support=[[1, 2]])], "R11-E.1")
        self.assertEqual((result["status"], result["service"], result["explicit"]), ("Yes", 1, 0))
        self.assertEqual(result["trail"][0]["entries"], inspection["positions"])


if __name__ == "__main__":
    unittest.main()
