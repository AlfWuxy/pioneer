"""只用符号、孤立词组和位置结构检查反查工具。"""
from copy import deepcopy
import json
from pathlib import Path
import re
import subprocess
import sys
import unittest
from unittest.mock import patch

from tools import review_cues as rc


def item(kind, **kwargs):
    return dict(kind=kind, start=4, end=6, **kwargs)


def cli(data, *args):
    return subprocess.run([sys.executable, "-B", str(rc.ROOT / "tools/review_cues.py"), *args],
                          cwd=Path(__file__).resolve().parent, input=data, capture_output=True)


class CueTests(unittest.TestCase):
    def test_open_heads_and_qualifiers(self):
        for phrase, group in [("YOU can also now XYZ", "choice"), ("applicants are allowed to XYZ", "choice"),
                              ("◇ urges local tenants to XYZ", "request"), ("you shouldn’t XYZ", "direct"),
                              ("Please safely XYZ", "direct"), ("If ▢, don’t XYZ", "avoid"),
                              ("• Never XYZ", "avoid"), ("1) refrain from XYZ", "avoid")]:
            with self.subTest(phrase=phrase):
                self.assertEqual(rc.heads(phrase), [((phrase.index("XYZ"), len(phrase)), [group])])

    def test_command_gate_and_order(self):
        self.assertFalse(rc.heads("XYZ □"))
        self.assertFalse(rc.heads("★ check □"))
        self.assertFalse(rc.heads("youth can XYZ"))
        self.assertEqual(rc.heads("1) • check □"), [((5, 10), ["command"])])
        self.assertEqual(rc.heads("DO NOT check □"), [((7, 12), ["avoid"])])
        self.assertEqual(rc.heads("Check ◇ please XYZ"), [((0, 5), ["command"]), ((15, 18), ["direct"])])

    def test_dedup_preserves_both_reasons(self):
        same = re.compile(r"(?P<head>XYZ)")
        with patch.object(rc, "CUES", {"zz": same, "aa": same}):
            self.assertEqual(rc.heads("XYZ"), [((0, 3), ["aa", "zz"])])

    def test_locator_precedence_and_touching(self):
        p = [6, 8]
        self.assertEqual(rc.locate([item("A"), item("U")], p), "apart")
        self.assertEqual(rc.locate([item("B", verb=[6, 8])], p), "background")
        rows = [item("X", obj=[5, 7]), item("U", verb=[7, 9])]
        self.assertEqual(rc.locate(rows, p), "pending")
        rows.append(item("S", route_target=p))
        self.assertEqual(rc.locate(rows, p), "other_positive")
        for terms in ({"verb": p}, {"route_verb": p}, {"contact_methods": [["phone", *p]]}):
            self.assertEqual(rc.locate([*rows, item("P", **terms)], p), "verb")
            self.assertEqual(rc.locate([item("A", **terms), *rows], p), "verb")

    def test_context_is_mutually_exclusive(self):
        p, s = (7, 9), (1, 10)
        self.assertEqual(rc.context([item("X", cue=p)], p, s), "separate")
        self.assertEqual(rc.context([item("U", clause=[1, 10])], p, s), "same_sentence")
        self.assertEqual(rc.context([item("S", support=[p]), item("U")], p, s), "support")
        self.assertEqual(rc.context([item("U", purpose_span=p)], p, s), "support")
        self.assertEqual(rc.context([dict(kind="P", start=10, end=11)], p, s), "separate")

    def test_priority_matches_withheld_reason(self):
        self.assertEqual(len(rc.priority_ids()), 55)
        _, lex = rc.modern.review_context()
        links = rc.priorities("file ▢ complaint", (0, 4), lex)
        self.assertEqual(links["K-R05-05/p5"], ["part.co_anchor", "sentence.co_anchor"])
        blocked = rc.priorities("file ▢ complaint ▢ landlord", (0, 4), lex)
        self.assertEqual(blocked["K-R05-05/p5"], ["part.exclude", "sentence.exclude"])
        self.assertNotIn("landlord", json.dumps(blocked))

    def test_priority_sentence_and_clause(self):
        _, lex = rc.modern.review_context()
        links = rc.priorities("file ▢; complaint", (0, 4), lex)
        self.assertEqual(links["K-R05-05/p5"], ["sentence.co_anchor"])
        links = rc.priorities("★; file ▢ complaint", (3, 7), lex)
        self.assertEqual(links["K-R05-05/p5"], ["part.co_anchor", "sentence.co_anchor"])

    def test_no_classifier_mutation_or_relabeling(self):
        sample = "Please XXX\nPlease YYY\nPlease ZZZ"
        left = {"trail": [item("U", obj=[7, 10])]}
        right = {"trail": [item("P", verb=[18, 21]), item("X", obj=[29, 32])]}
        before = deepcopy((left, right))
        with patch.object(rc, "analyze", side_effect=[left, right]) as fn:
            r = rc.audit(sample, details=True)
        self.assertEqual([c.args for c in fn.call_args_list], [(sample, rc.OLD), (sample, rc.NEW)])
        self.assertEqual((left, right), before)
        self.assertEqual([r["counts"][k] for k in ("heads", "linked", "review")], [3, 2, 1])
        self.assertEqual(r["prompts"][0]["head"], [29, 32])
        self.assertEqual(set(r), {"before", "after", "counts", "prompts"})

    def test_unicode_offsets_and_privacy(self):
        t = "🚦□\r\nYou may also BLUUE ★\r\nPLEASE DDD-SS"
        r = rc.audit(t, details=True)
        self.assertEqual([t[slice(*p["head"])] for p in r["prompts"]], ["BLUUE", "DDD-SS"])
        self.assertNotIn("BLUUE", json.dumps(r))
        self.assertNotIn("DDD-SS", json.dumps(r))
        brief = rc.audit(t)
        self.assertNotIn("prompts", brief)
        self.assertEqual(brief["counts"], r["counts"])
        self.assertEqual(brief["counts"]["review"], 2)

    def test_no_cues_is_not_a_scope_decision(self):
        record = rc.audit("★", details=True)
        self.assertEqual(record["prompts"], [])
        self.assertFalse(record["counts"]["heads"])
        self.assertFalse(set(record) & {"status", "decisions", "n_steps", "primary"})
        for bad in (" ", None, b"XYZ"):
            with self.assertRaises(ValueError):
                rc.audit(bad)

    def test_cli_does_not_echo_input(self):
        for args in ([], ["--details"]):
            proc = cli(b"Please UNSEENMARKER", *args)
            self.assertEqual(proc.returncode, 0)
            self.assertNotIn(b"UNSEENMARKER", proc.stdout + proc.stderr)
            self.assertEqual("prompts" in json.loads(proc.stdout), bool(args))

    def test_cli_rejects_bad_inputs_without_rows(self):
        for data in (b"", b" \t", b"UNSEENMARKER\xff"):
            proc = cli(data, "--details")
            self.assertEqual(proc.returncode, 2)
            self.assertFalse(proc.stdout)
            self.assertNotIn(b"UNSEENMARKER", proc.stderr)

    def test_compound_introductions_and_incomplete_cues(self):
        for prefix in ("please do not", "please don’t", "PLEASE refrain from", "make sure to",
                       "please make sure to", "please remember to immediately", "you may also please",
                       "when □, never immediately"):
            t = prefix + " XYZ"
            with self.subTest(prefix=prefix):
                self.assertEqual([p for p, groups in rc.heads(t)], [(len(prefix) + 1, len(t))])
        for t in ("please now", "you may not", "please do not", "make sure to", "please make sure to"):
            self.assertFalse(rc.heads(t))

    def test_supplementary_locations(self):
        p = [7, 9]
        for key in ("issues", "components", "information"):
            self.assertEqual(rc.context([item("A", **{key: [p]})], p, (1, 10)), "support")
        for key in ("context", "against_span", "examples_span", "availability_span",
                    "alternative_cue", "acceptance"):
            self.assertEqual(rc.context([item("U", **{key: p})], p, (1, 10)), "support")

    def test_unexpected_error_cli_privacy(self):
        import io
        from contextlib import redirect_stdout, redirect_stderr
        stream = io.TextIOWrapper(io.BytesIO(b"UNSEENMARKER"), encoding="utf-8")
        out, err = io.StringIO(), io.StringIO()
        with patch.object(sys, "argv", ["review_cues.py"]), patch.object(sys, "stdin", stream), \
                redirect_stdout(out), redirect_stderr(err), \
                patch.object(rc, "analyze", side_effect=RuntimeError("UNSEENMARKER")), \
                self.assertRaises(SystemExit) as caught:
            rc.main()
        self.assertEqual(caught.exception.code, 2)
        self.assertFalse(out.getvalue())
        self.assertNotIn("UNSEENMARKER", err.getvalue())
        stream.close()
