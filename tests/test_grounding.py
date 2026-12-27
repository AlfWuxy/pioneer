"""E.3.3 的结构测试。只使用符号、字段与位置，无需报道或外部服务。"""
from copy import deepcopy
from itertools import permutations
import re
import unittest
from unittest.mock import patch

from actiondict import DEFAULT, VERSIONS, analyze, compare, grounding as gr, guidance, measures
from tests.test_guidance import item


def legacy(x=10, y=13, **fields):
    options = dict(rule="A.context", verb=None, obj=[x, y], core="K-R01-03", clause=[0, 36])
    options.update(fields)
    return item("A", x, y, **options)


def reading(**kwargs):
    data = dict(operation="check_in", core=None, verb=(3, 7), obj=(9, 15), cue=(0, 15), direction="do")
    return gr.Reading(**{**data, **kwargs})


def screen(rows, *choices, offset=0):
    result = deepcopy(rows)
    with patch.object(gr.evidence, "review"), patch.object(gr, "_choices", return_value=choices):
        gr.review("◇" * (36 + offset), "◇" * 36, offset, result)
    return measures.summarize(result, {"status": "Yes"})


class LinkScreenTests(unittest.TestCase):
    def test_unbound_object_is_a_machine_check(self):
        seed = legacy()
        original = deepcopy(seed)
        out = screen([seed])
        self.assertEqual(seed, original)
        r, = out["trail"]
        self.assertEqual((r["kind"], r["rule"], r["review_basis"]), ("U", "U.action_link", "machine_link"))
        self.assertEqual(r["candidate_span"], [10, 13])
        self.assertIsNone(r["obj"])
        self.assertIsNone(r["verb"])
        self.assertEqual(r["possible"], ["A"])
        self.assertEqual(out["status"], "Check")
        self.assertEqual(out["decisions"]["any"], "Check")
        for k in ("public", "service"):
            self.assertEqual(out["decisions"][k], "No")

    def test_retains_confirmed_service_or_participation(self):
        prompt = legacy()
        for k, status in (("S", "Yes"), ("P", "Check"), ("A", "Yes")):
            other = item(k, 20, 27, entries=[["place", 20, 25]] if k == "S" else [])
            out = screen([prompt, other])
            self.assertEqual(out["trail"][1], other)
            self.assertEqual(out["status"], status)
            self.assertEqual(out["decisions"]["any"], "Yes")
            self.assertEqual(out["uncertain"], 1)

    def test_only_one_inherited_path_is_in_scope(self):
        base = [legacy(rule="A.nominal"), legacy(rule="A.link"), legacy(verb=[2, 4]),
                item("P"), item("U"), item("X"), item("B"), item("R0")]
        self.assertEqual(screen(base, reading())["trail"], base)

    def test_explicit_link_has_separate_anchors_and_no_copied_step(self):
        out = screen([legacy()], reading())
        r, = out["trail"]
        self.assertEqual((r["kind"], r["rule"]), ("A", "A.check_in"))
        self.assertEqual((r["start"], r["end"], r["candidate_span"]), (3, 15, [10, 13]))
        self.assertEqual((r["verb"], r["obj"], r["cue"]), ([3, 7], [9, 15], [0, 15]))
        self.assertIsNone(r["core"])
        self.assertEqual(r["topic"], "pending")
        self.assertIsNone(out["n_steps"])
        self.assertNotIn("review_basis", r)

    def test_action_with_no_object_does_not_borrow_an_adverb(self):
        q = reading(operation="evacuate", core="K-R01-01", obj=None, cue=(0, 7))
        out = screen([legacy(3, 7, core=q.core)], q)
        row, = out["trail"]
        self.assertEqual(row["verb"], [3, 7])
        self.assertEqual(row["end"], 7)
        self.assertIsNone(row["obj"])
        self.assertEqual(out["status"], "Yes")
        self.assertEqual(screen([legacy(3, 7)], q)["status"], "Check")

    def test_only_complete_support_can_reposition_an_anchor(self):
        q = reading(support=((17, 26),))
        ok = screen([legacy(18, 24)], q)["trail"][0]
        self.assertEqual(ok["rule"], "A.check_in")
        self.assertEqual(ok["support"], [[17, 26]])
        for a, b in ((15, 17), (14, 18), (24, 30), (16, 28), (2, 5)):
            self.assertEqual(screen([legacy(a, b)], q)["status"], "Check")

    def test_no_binding_to_shared_lead(self):
        q = reading(verb=(14, 18), obj=(20, 24), cue=(0, 24), support=((0, 10),))
        self.assertEqual(screen([legacy(3, 5)], q)["status"], "Check")

    def test_no_binding_across_clause_boundary(self):
        for edge in ([4, 17], [0, 14]):
            self.assertEqual(screen([legacy(clause=edge)], reading())["status"], "Check")

    def test_explicit_material_list_may_complete_an_object(self):
        q = reading(operation="handle_materials")
        r, = screen([legacy(clause=[10, 16])], q)["trail"]
        self.assertEqual(r["clause"], [3, 16])
        self.assertEqual(r["rule"], "A.handle_materials")
        self.assertEqual(screen([legacy(4, 5, clause=[4, 16])], q)["status"], "Check")

    def test_direction_conflict_does_not_make_an_opposite_instruction(self):
        q = reading(direction="avoid")
        r, = screen([legacy()], q)["trail"]
        self.assertEqual((r["rule"], r["direction"]), ("U.direction_scope", "pending"))
        self.assertEqual(screen([legacy(direction="avoid")], q)["status"], "Yes")

    def test_competing_bindings_are_invariant_to_rule_order(self):
        for order in permutations([reading(), reading(operation="other")]):
            self.assertEqual(screen([legacy()], *order)["status"], "Check")

    def test_two_anchors_and_an_occupied_verb_cannot_create_extra_steps(self):
        for order in permutations([legacy(9, 11), legacy(12, 15)]):
            result = screen(list(order), reading())
            self.assertEqual([r["rule"] for r in result["trail"]], ["U.anchor", "U.anchor"])
        q = item("A", 3, 15, verb=[3, 7])
        result = screen([legacy(), q], reading())
        self.assertEqual(result["n_actions"], 1)
        self.assertEqual(result["trail"][0]["rule"], "U.anchor")

    def test_one_verb_two_claimants_by_different_objects_still_requires_review(self):
        a, b = reading(), reading(obj=(17, 22), cue=(0, 22))
        # 两条候选的主范围可以重叠。不能把同一动词解释成两个自动步骤。
        result = screen([legacy(3, 5), legacy(18, 20)], a, b)
        self.assertEqual(result["n_actions"], 0)
        self.assertEqual(result["status"], "Check")
        self.assertTrue(all(r["rule"] == "U.anchor" for r in result["trail"]))

    def test_overlap_blocks_an_occupied_verb_but_touching_does_not(self):
        for used, expected in (([3, 6], 1), ([6, 8], 1), ([2, 9], 1), ([4, 6], 1), ([7, 9], 2), ([1, 3], 2)):
            with self.subTest(used=used):
                other = item("A", 0, 10, verb=used)
                out = screen([legacy(), other], reading())
                self.assertEqual(out["n_actions"], expected)

    def test_distinct_anchors_but_overlapping_new_verbs_compete(self):
        a = reading(verb=(4, 8), obj=(9, 12), cue=(4, 12))
        b = reading(verb=(7, 10), obj=(13, 19), cue=(7, 19))
        for order in permutations([a, b]):
            out = screen([legacy(4, 6), legacy(16, 18)], *order)
            self.assertEqual(out["status"], "Check")
            self.assertEqual(out["n_actions"], 0)

    def test_absolute_offsets_and_alternative_marker(self):
        q = reading(alternative=(1, 2), support=((16, 20),))
        r, = screen([legacy(30, 33, clause=[20, 56])], q, offset=20)["trail"]
        self.assertEqual((r["verb"], r["obj"]), ([23, 27], [29, 35]))
        self.assertEqual(r["alternative_cue"], [21, 22])
        self.assertEqual(r["support"], [[36, 40]])

    def test_form_positions_are_separate_from_instructions(self):
        r = legacy(29, 31, clause=[25, 35])
        def scope(prefix):
            return {1: (0, "do"), 9: (4, "do")}.get(len(prefix))
        with patch.object(gr, "_FORMS_IN_TEXT", re.compile("◆")), patch.object(gr.relations, "authority", scope):
            gr._review_positions(r, "◇"*6+"◆◇◇◆◇◇◆"+"◇"*4, 20)
        self.assertEqual(r["verb_candidates"], [[26, 27], [29, 30], [32, 33]])
        self.assertEqual(r["directive_candidates"], [[24, 30]])
        self.assertEqual(r["part_only_candidates"], [[25, 27]])
        self.assertIsNone(r["verb"])

    def test_other_clause_has_its_own_scope(self):
        r = legacy(clause=[8, 20])
        with patch.object(gr.relations, "dispute", side_effect=lambda x: "◆" in x):
            self.assertFalse(gr._conflict(None, r, "◆"+"◇"*23, 0))
            self.assertTrue(gr._conflict(reading(), r, "◆"+"◇"*23, 0))
            self.assertFalse(gr._conflict(None, r, "◇"*20+"◆", 0))

    def test_every_earlier_scoped_version_remains_comparable(self):
        latest = "R11-E.3.3"
        self.assertEqual(VERSIONS[-1], latest)
        self.assertEqual(DEFAULT, "R11-E.1")
        self.assertEqual(analyze("◇")["version"], DEFAULT)
        for v in VERSIONS[VERSIONS.index("R11-E.2"):]:
            for pair in ((v, latest), (latest, v)):
                comp = compare("◇", *pair)
                self.assertEqual(set(comp["by_scope"]), set(measures.SCOPES))
                self.assertTrue(all(r["status"] == ["No", "No"] for r in comp["by_scope"].values()))
