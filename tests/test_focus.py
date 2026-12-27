"""只用坐标、字段和机构公开用语的短形式检查边界。来源见 docs/focus.md。"""
import csv
from copy import deepcopy
from itertools import product
from pathlib import Path
import unittest
from unittest.mock import patch

from actiondict import DEFAULT, SCOPED_VERSIONS, VERSIONS, analyze, compare, focus, measures, protection
from tests.test_guidance import item, spec


def record(kind="A", **kw):
    fields = dict(verb=[12, 15], obj=[17, 22], rule="A.link" if kind == "A" else "R.weak_A")
    return item(kind, 12, 22, **dict(fields, **kw))


def main_action(kind="A", **kw):
    return item(kind, 4, 23, **dict(dict(verb=[4, 8], obj=[10, 23], operation="main"), **kw))


def apply(old, parent=None, span=None, **kw):
    parent = parent or main_action()
    focus._fold([*old, parent], [10, 16] if span is None else span, "embedded_object", parent, **kw)


class IndependentEvidence(unittest.TestCase):
    def test_single_duplicate_keeps_history_location(self):
        for kind in ("A", "U"):
            r = record(kind)
            apply([r])
            self.assertEqual((r["rule"], r["start"], r["end"], r["scope_source"]),
                             ("X.embedded_object", 12, 22, [10, 16]))
            self.assertIsNone(r["step"])
            self.assertIsNone(r["verb"])

    def test_competing_or_time_signals_untouched(self):
        for reason in ("U.anchor", "R.time_check", "U.prior_scope", "U.direction_scope", "U.audience"):
            r = record("U", rule=reason, candidate_span=[12, 15], possible=["A"])
            prior = deepcopy(r)
            apply([r])
            self.assertEqual(r, prior)

    def test_independent_pending_evidence_not_deleted(self):
        for attr in ("alternatives", "review_fields", "risks", "support", "entries", "date_pending"):
            r = record("U", **{attr: ["independent"]})
            before = deepcopy(r)
            apply([r])
            self.assertEqual(r, before)

    def test_protected_old_role_never_silenced(self):
        for attr in ({"reader_confirmed": True}, {"possible": ["P", "A"]}, {"prior": "S"}, {"operation": "other"}):
            r = record("U", **attr)
            before = deepcopy(r)
            apply([r])
            self.assertEqual(r, before)

    def test_competing_object_preserved(self):
        for change in ({"obj": [33, 38]}, {"obj": [19, 33]}, {"support": [[27, 38]]},
                       {"direction": "avoid"}, {"review_fields": ["topic"]}, {"risks": ["time_link"]}):
            r = record(**change)
            before = deepcopy(r)
            apply([r])
            self.assertEqual(r["kind"], "U")
            self.assertEqual(r["rule"], "U.action_link")
            self.assertIsNone(r["step"])
            for attr in ("verb", "obj", "core", "direction", "support", "risks"):
                self.assertEqual(r[attr], before[attr])
            self.assertTrue(set(r["review_fields"]).issuperset(before.get("review_fields", [])))

    def test_referent_and_examples_explain_the_object(self):
        for attr in ("referent_span", "examples_span", "purpose_span"):
            r = record(obj=[36, 41])
            apply([r], main_action(**{attr: [34, 45]}))
            self.assertEqual(r["kind"], "X")

    def test_any_partial_contact_is_insufficient(self):
        for span in ([7, 12], [10, 14], [14, 20], [15, 20]):
            r = record()
            before = deepcopy(r)
            apply([r], span=span)
            self.assertEqual(r, before)

    def test_distinct_verb_has_priority_over_an_old_candidate(self):
        r = record("U", verb=[1, 4], candidate_span=[12, 15], rule="U.action_link", review_basis="machine_link")
        before = deepcopy(r)
        apply([r], object_only=True)
        self.assertEqual(r, before)

    def test_unconfirmed_parent_does_not_suppress(self):
        a, b = record(), record("U")
        apply([a, b], main_action("U"))
        self.assertEqual([a["kind"], b["kind"]], ["U", "U"])
        self.assertEqual(b["rule"], "R.weak_A")

    def test_competing_anchors_never_use_iteration_order(self):
        for reverse in (False, True):
            a, b = record(), record("U")
            apply([a, b] if reverse else [b, a])
            self.assertEqual((a["kind"], b["kind"]), ("U", "U"))

    def test_candidates_requiring_reread_keep_their_status(self):
        for field in ({"verb_candidates": [[12, 14]]}, {"review_basis": "machine_form"},
                      {"review_fields": ["topic"]}, {"candidate_span": [11, 18]}):
            base = dict(verb=None, obj=None, rule="U.action_link", review_basis="machine_link", candidate_span=[11, 15])
            r = record("U", **dict(base, **field))
            prior = deepcopy(r)
            apply([r], object_only=True)
            self.assertEqual(prior, r)

    def test_nested_alias_needs_same_core_start_and_target(self):
        p = main_action()
        for change, expected in (({}, "X"), ({"core": "D"}, "A"), ({"verb": [3, 8]}, "A"),
                                 ({"verb": [5, 8]}, "A"), ({"obj": [35, 39]}, "A")):
            r = record(**dict({"verb": [4, 7]}, **change))
            apply([r], p, [4, 8], nested=True)
            self.assertEqual(r["kind"], expected)


class Coordinates(unittest.TestCase):
    def test_components_do_not_add_extra_reader_actions(self):
        p = spec(operation="apply_permits", components=[(3, 6), (10, 14)], connector=(7, 9))
        r = record()
        focus.annotate(r, p, 5, None)
        self.assertEqual(r["components"], [[8, 11], [15, 19]])
        self.assertEqual(r["alternative_cue"], [12, 14])
        self.assertIn("coordinated_objects", r["review_fields"])
        self.assertIsNone(r["step"])
        self.assertEqual(measures.summarize([r], {"status": "Yes"})["n_actions"], 1)

    def test_secondary_locations_are_independent(self):
        p = spec(purpose=(6, 13), referent=(0, 2), method=(2, 5), examples=(13, 27))
        r = record()
        focus.annotate(r, p, 11, None)
        self.assertEqual([r[k+"_span"] for k in ("purpose", "referent", "method", "examples")],
                         [[17, 24], [11, 13], [13, 16], [24, 38]])

    def test_form_deadline_and_both_choices_survive(self):
        # 加州应急部门清障表所在句的选项与日期。主动作位置用符号代替。
        tail = " by April 15, 2025, either opting into the program or opting out."
        proposal = spec(operation="entry_form")
        with patch.object(focus.choices, "candidates", return_value=[("A", proposal)]):
            [(role, p)] = focus.candidates("◇◇" + tail)
        self.assertEqual((role, p["operation"], p["core"]), ("A", "submit_entry_choice", None))
        s = "◇◇" + tail
        self.assertEqual(s[slice(*p["restrictions"][0])], "by April 15, 2025")
        self.assertEqual(s[slice(*p["connector"])], "or")
        self.assertEqual(len(p["components"]), 2)
        self.assertEqual(p["cue"][1], p["components"][-1][1])
        self.assertEqual(p["end"], 2)
        self.assertNotIn("components", proposal)

    def test_air_constraint_governs_only_one_action(self):
        # 洛县公共卫生问答，空气质量段。
        s = "• Limit outdoor activity and wear an N95 mask if needed."
        acts = {p["operation"]: p for p in protection.actions(s)}
        self.assertEqual(set(acts), {"limit_outdoors", "wear_protection"})
        for name, p in acts.items():
            r = record(condition_cues=[[3, 5]])
            focus.annotate(r, p, 0, None)
            if name == "limit_outdoors":
                self.assertEqual((p["direction"], r["restriction"], r["condition_cues"]), ("avoid", "limit", []))
            else:
                self.assertEqual(s[slice(*p["restrictions"][0])], "if needed")
                self.assertEqual(p["direction"], "do")

    def test_topic_does_not_follow_from_a_purpose_free_mention(self):
        # 结构分支检查。这里使用原有的提示字段，不构造新闻句。
        p = spec(operation="raised_beds", core=None, pending=True, review_fields=["purpose"])
        self.assertEqual(focus.g._decision("A", p, True, False), ("U", "object_link"))

    def test_direct_object_distinct_from_purpose(self):
        # 洛县公共工程署防雨段。
        parts = list(protection.actions("Use sandbags to direct runoff and protect structures."))
        self.assertEqual(len(parts), 1)
        self.assertEqual(parts[0]["operation"], "use_sandbags")
        self.assertLess(parts[0]["end"], parts[0]["purpose"][0])

    def test_positive_requires_event_even_when_structure_is_known(self):
        for event, contested, pending in product((False, True), repeat=3):
            mode = focus.g._decision("A", spec(pending=pending), event, contested)[0]
            self.assertEqual(mode == "A", event and not contested and not pending)

    def test_nested_and_punctuation_do_not_expand_an_object(self):
        for x, y in (([0, 3], [2, 5]), (None, [2, 5]), ([1, 3], [3, 5]), ([0, 2], None)):
            self.assertFalse(focus._within_pair(x, y))
        self.assertTrue(focus._within_pair((1, 5), [2, 3]))

    def test_version_boundaries(self):
        new = "R11-E.3.5"
        self.assertEqual(VERSIONS[-1], new)
        self.assertEqual(DEFAULT, "R11-E.1")
        self.assertEqual(analyze("◇")["version"], DEFAULT)
        for version in VERSIONS:
            for a, b in ((new, version), (version, new)):
                result = compare("◇", a, b)
                self.assertEqual("by_scope" in result, version in SCOPED_VERSIONS or version == "R11-E.2")
                for z in result.get("by_scope", {}).values():
                    self.assertEqual(z["status"], ["No", "No"])

    def test_prior_rules_and_sources_reachable(self):
        root = Path(__file__).resolve().parents[1]
        with (root/"dictionary/cores.csv").open(encoding="utf-8-sig", newline="") as f:
            cores = {r[0] for r in csv.reader(f)}
        doc = (root/"docs/focus.md").read_text(encoding="utf-8")
        for op, core, direction, rx in protection._FRAMES:
            self.assertIn(core, cores)
            self.assertIn(chr(96) + op + chr(96), doc)
            self.assertIn(direction, {"do", "avoid"})
            self.assertTrue({"v", "o"} <= set(rx.groupindex))
