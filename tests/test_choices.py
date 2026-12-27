"""用字段、符号和独立词项检验语义与版本边界。无须报道或联网。"""
from copy import deepcopy
import re
import unittest
from unittest.mock import patch

from actiondict import DEFAULT, SCOPED_VERSIONS, VERSIONS, analyze, compare, evidence, guidance, measures
from actiondict import choices as ch, participation as part
from tests.test_guidance import item, spec


def proposed(clause, pattern, items=(), additions=()):
    with patch.object(ch, "_public", return_value=iter(additions)), patch.object(ch, "_choices", return_value=iter(())):
        with patch.object(ch, "_DIRECT", re.compile(pattern)):
            return list(evidence.combine(ch._prepare(clause, items)))


def task(target, **kw):
    return item("A", 5, 24, verb=target, rule="A.link", **kw)


class PhraseRole(unittest.TestCase):
    def test_interior_includes_whole_range_but_not_edge_contact(self):
        self.assertTrue(ch._inside((3, 9), [3, 9]))
        for p in (None, [], (3, 3), (0, 3), (9, 15), (2, 8), (7, 12)):
            self.assertFalse(ch._inside(p, [3, 9]))

    def test_embedded_noun_without_an_action_goes_to_reader_review(self):
        old = task([11, 17])
        ch._nouns("small claims court", 5, [old])
        self.assertEqual((old["kind"], old["rule"]), ("U", "U.nominal_link"))
        self.assertEqual(old["possible"], ["A"])
        self.assertEqual(old["review_basis"], "machine_form")
        for k in ("verb", "obj", "core", "step"):
            self.assertIsNone(old[k])
        self.assertEqual(measures.decision([old], "any"), "Check")
        self.assertEqual(measures.decision([old], "public"), "No")

    def test_court_name_has_no_second_action(self):
        old = task([11, 17])
        proper = item("A", 2, 23, obj=[5, 23], operation="sue_landlord")
        ch._nouns("small claims court", 5, [old, proper])
        self.assertEqual(old["rule"], "X.embedded_noun")
        self.assertEqual(measures.summarize([old, proper], {"status": "Yes"})["n_actions"], 1)

    def test_reverse_reading_cannot_resolve_earlier_evidence(self):
        old = task([11, 17])
        proper = item("A", 2, 23, obj=[5, 23], operation="sue_landlord", direction="avoid")
        ch._nouns("small claims court", 5, [old, proper])
        self.assertEqual(old["kind"], "U")

    def test_independent_support_and_risks_survive(self):
        for extra in ({"support": [[1, 3]]}, {"risks": ["state_past"]}):
            old = task([11, 17], **extra)
            proper = item("A", 2, 23, obj=[5, 23], operation="sue_landlord")
            ch._nouns("small claims court", 5, [old, proper])
            self.assertEqual(old["kind"], "U")
            for k, v in extra.items():
                self.assertEqual(old[k], v)

    def test_ordinary_verb_or_nominal_instruction_unchanged(self):
        records = [task([5, 9]), item("A", 5, 18, rule="A.nominal", verb=[12, 18])]
        saved = deepcopy(records)
        ch._nouns("file a report", 5, records)
        self.assertEqual(records, saved)

    def test_report_noun_alone_does_not_identify_an_action(self):
        old = task([12, 18])
        old["rule"] = "A.general"
        ch._nouns("file a report", 5, [old])
        self.assertEqual(old["kind"], "U")

    def test_held_candidate_cannot_clear_another_hold(self):
        old = task([11, 17])
        maybe = item("U", 2, 23, obj=[5, 23], operation="sue_landlord", possible=["A"])
        ch._nouns("small claims court", 5, [old, maybe])
        self.assertEqual([old["kind"], maybe["kind"]], ["U", "U"])


class ComplaintFields(unittest.TestCase):
    def probe(self, **change):
        p = dict(spec(operation="complaint", end=3, recipient="pending", topic="pending",
                      pending=True, review_fields=["topic", "recipient"], issues=[]), **change)
        before = deepcopy(p)
        with patch.object(ch, "_DAMAGE", re.compile("◇(?P<issue>◆+)")):
            with patch.object(ch, "_AGENCY", re.compile("◇(?P<name>●+)")):
                out = ch._complaint(p, "◇"*4+"◆"*6+"◇"+"●"*3)
        self.assertEqual(p, before)
        return out

    def test_existing_partial_issue_is_extended_once(self):
        for tip in ([], [(7, 10)], [(4, 10)]):
            r = self.probe(issues=tip, pending=not tip)
            self.assertEqual(r["issues"], [(4, 10)])
            self.assertEqual(r["recipient_span"], (11, 14))
            self.assertEqual(r["review_fields"], ["topic"])
            self.assertEqual(r["topic"], "pending")
            self.assertFalse(r["pending"])

    def test_additional_issue_preserved(self):
        r = self.probe(issues=[(0, 1), (7, 8)])
        self.assertEqual(r["issues"], [(0, 1), (4, 10)])

    def test_no_positive_enrichment_when_direction_is_reversed(self):
        r = self.probe(direction="avoid")
        self.assertEqual(r["issues"], [])
        self.assertTrue(r["pending"])

    def test_provider_and_recipient_are_different(self):
        p = spec(operation="complaint", recipient="pending", issues=[(3, 5)], pending=False)
        for prep in ("about", "against", "with", "to"):
            pattern = re.compile("(?P<link>"+prep+")(?P<org>◆+)")
            pos = 2 + len(prep)
            candidate = dict(p, issues=[(pos, pos+2)])
            with patch.object(ch, "_PROVIDER", pattern):
                out = ch._complaint(candidate, "◇◇"+prep+"◆◆")
            self.assertEqual(out["issues"], [])
            if prep in ("to", "with"):
                self.assertEqual(out["recipient_span"], (pos, pos+2))
                self.assertTrue(out["pending"])
            else:
                self.assertEqual(out["against_span"], (pos, pos+2))
                self.assertEqual(out["recipient"], "pending")

    def test_condition_replaces_longer_cue_and_keeps_other_conditions(self):
        p = spec(scope_if=(2, 8))
        r = item("U", condition_cues=[[12, 36], [41, 49]])
        ch.annotate(r, p, 10, None)
        self.assertEqual(r["condition_cues"], [[12, 18], [41, 49]])


class Participation(unittest.TestCase):
    def test_exclusions_are_shared(self):
        for term in ("case intake", "customer satisfaction", "personal assistance", "visitor survey"):
            self.assertIsNotNone(part.NONCIVIC.search(term))
            with patch.object(ch, "_VOICE", re.compile(".*")):
                self.assertEqual(list(ch._public(term)), [])

    def test_role_and_verb_are_preserved(self):
        p = spec(operation="volunteer", core=part.SERVE, verb=None, obj=(0, 9),
                 start=0, end=9, nominal=True, cue=(0, 9))
        q = dict(p, nominal=False, verb=(0, 9), obj=(10, 19))
        (_, out), = proposed("volunteer", "^$", [("P", p), ("P", q)])
        self.assertEqual((out["verb"], out["obj"]), ((0, 9), (10, 19)))
        self.assertFalse(out.get("risk"))
        self.assertIsNone(p["verb"])

    def test_recruitment_noun_kept(self):
        p = spec(operation="volunteer", core=part.SERVE, verb=None, obj=(0, 9),
                 start=0, end=9, nominal=True, cue=(0, 13))
        (_, out), = proposed("volunteer"+"◇"*4, "^$", [("P", p)])
        self.assertIsNone(out["verb"])
        self.assertEqual(out["obj"], (0, 9))

    def test_explicit_feedback_and_method_merge_only_if_linked(self):
        p = spec(operation="participate", core=part.VOICE, verb=(1, 4), start=1, end=4)
        q = dict(p, start=8, end=17, verb=(8, 11), obj=(12, 17), lead_verb=(1, 4))
        (_, out), = proposed("◇"*20, "◆", [("P", p)], [q])
        self.assertEqual((out["verb"], out["obj"]), ((8, 11), (12, 17)))
        q.pop("lead_verb")
        self.assertEqual(len(proposed("◇"*20, "◆", [("P", p)], [q])), 2)

    def test_refined_survey_keeps_uncertainty(self):
        p = spec(operation="participate", core=part.VOICE, start=2, end=9, verb=(2, 9))
        for risk in ("risk", "pending", "audience_pending"):
            q = dict(p, verb=(2, 4), obj=(5, 9))
            (_, out), = proposed("◇"*12, "◆", [("P", dict(p, **{risk: True}))], [q])
            self.assertTrue(out[risk])
            self.assertEqual(out["obj"], (5, 9))

    def test_different_nominal_locations_are_distinct(self):
        p = spec(operation="donate", core=part.GIVE, verb=None, obj=(0, 2))
        q = dict(p, start=10, end=12, obj=(10, 12))
        self.assertEqual(len(proposed("◇"*12, "◆", [("P", p)], [q])), 2)

    def test_same_verb_two_readings_keep_object_conflict(self):
        p = spec(operation="donate", core=part.GIVE, obj=(4, 6))
        q = dict(p, obj=(12, 16))
        (_, out), = proposed("◇"*18, "◆", [("P", p)], [q])
        self.assertTrue(out["risk"])
        self.assertIsNone(out["obj"])
        self.assertEqual(out["contested"], [(4, 6), (12, 16)])

    def test_preparation_does_not_change_old_path(self):
        p = spec(core=part.SERVE, operation="volunteer")
        with patch.object(evidence.revision, "candidates", return_value=[("P", p)]):
            self.assertEqual(len(list(evidence.candidates("◇", prepare=lambda s, source: []))), 0)
            self.assertEqual(len(list(evidence.candidates("◇"))), 1)


class Interface(unittest.TestCase):
    def test_bidirectional_comparison(self):
        current = "R11-E.3.4"
        self.assertEqual(DEFAULT, "R11-E.1")
        self.assertEqual(VERSIONS[-1], current)
        self.assertEqual(set(VERSIONS[VERSIONS.index("R11-E.3"):]), SCOPED_VERSIONS)
        for previous in VERSIONS:
            for a, b in ((current, previous), (previous, current)):
                result = compare("◇", a, b)
                if previous in SCOPED_VERSIONS or previous == "R11-E.2":
                    self.assertEqual(set(result["by_scope"]), set(measures.SCOPES))
                    self.assertTrue(all(v["status"] == ["No", "No"] for v in result["by_scope"].values()))
                else:
                    self.assertNotIn("by_scope", result)
        self.assertEqual(analyze("◇")["version"], DEFAULT)
