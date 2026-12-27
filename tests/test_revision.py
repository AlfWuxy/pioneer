"""R11-E.3.1 的结构回归。只使用位置和决策条件，不合成报道。"""
from copy import deepcopy
import unittest
from unittest.mock import patch

from actiondict import DEFAULT, analyze, compare, guidance, links, measures, options, revision, services
from tests.test_guidance import item, spec


def decide(previous, role, p, event=True):
    # 直接固定结构条件，避免从自造语句反推规则。
    current = deepcopy(previous)
    engine, lexicon = guidance.modern.review_context()
    with patch.object(revision, "candidates", return_value=[(role, p)]):
        extra = guidance._audit_sentence("□" * 64, (0, 64), previous, current, event,
                                         engine, lexicon, revision=revision)
    rows = current + extra
    return measures.summarize(rows, {"status": "No"})


class LinkTests(unittest.TestCase):
    def test_anchor_and_retraction_use_same_relation(self):
        old = item("X", 3, 20, rule="keep.X", prior_rule="N1.next", verb=[3, 6],
                   obj=[11, 20], support=[[31, 41]], core="C")
        p = spec(start=3, end=20, verb=(3, 10), obj=(11, 20), core=None, related_core="C")
        for proposal in (p, dict(p, core="C")):
            self.assertEqual(links.relation(old, proposal, 0), "possible")
            out = decide([old], "A", proposal)
            self.assertEqual(out["status"], "Check")
            self.assertEqual(len(out["trail"]), 1)
            self.assertEqual(out["trail"][0]["support"], [[31, 41]])
        same = dict(p, verb=(3, 6))
        self.assertEqual(links.relation(old, same, 0), "same")
        self.assertEqual(decide([old], "A", same)["status"], "No")

    def test_shared_verb_different_object(self):
        old = item("X", 3, 20, verb=[3, 6], obj=[11, 20], rule="keep.X", prior_rule="1f.revoked")
        p = spec(start=3, end=31, verb=(3, 6), obj=(22, 31))
        self.assertEqual(links.relation(old, p, 0), "")
        result = decide([old], "A", p)
        self.assertEqual([row["kind"] for row in result["trail"]], ["X", "A"])
        self.assertEqual(result["status"], "Yes")

    def test_contact_name_and_bound_number(self):
        original = item("U", 3, 31, verb=[3, 6], obj=[22, 31])
        p = spec(start=3, end=20, operation="fema_contact", verb=(3, 6), obj=(11, 20))
        self.assertEqual(links.relation(original, p, 0), "")
        connected = dict(p, route_target=(22, 31))
        self.assertEqual(links.relation(original, connected, 0), "same")
        self.assertEqual(len(decide([original], "A", connected)["trail"]), 1)
        self.assertEqual(links.relation(original, dict(connected, operation="other"), 0), "")

    def test_same_location_competing_roles(self):
        for first, second in (("A", "P"), ("P", "A")):
            original = item(first)
            before = deepcopy(original)
            result = decide([original], second, spec(core="other"))
            self.assertEqual(original, before)
            self.assertEqual(len(result["trail"]), 1)
            self.assertEqual(result["trail"][0]["rule"], "U.audience")
            self.assertEqual(result["decisions"]["any"], "Yes")
            for scope in ("public", "resident"):
                self.assertEqual(result["decisions"][scope], "Check")
            doubtful = decide([original], second, spec(risk=True))
            self.assertEqual(doubtful["decisions"]["any"], "Check")
            self.assertEqual(doubtful["trail"][0]["possible"], ["A", "P"])

    def test_competing_direction_cannot_be_outvoted(self):
        for code in ("A", "P"):
            out = decide([item(code)], "P", spec(direction="avoid"))
            self.assertEqual(out["decisions"]["any"], "Check")
            self.assertEqual(out["trail"][0]["direction"], "pending")

    def test_prior_review_keeps_every_support_location(self):
        old = [item("U", rule="R.time_check", support=[[6, 8]]),
               item("X", rule="N1", support=[[12, 15]], obj=None, verb=None, core=None)]
        out = decide(old, "A", spec())
        self.assertEqual(out["status"], "Check")
        self.assertEqual(out["trail"][0]["support"], [[6, 8], [12, 15]])

    def test_unrelated_service_cannot_replace_action(self):
        with_service = item("S", core="C", entries=[["place", 0, 2]])
        idx, reason, prior = links.bind([with_service], set(), "A", spec(), 0)
        self.assertEqual((idx, reason, prior), (None, "", []))


class WindowTests(unittest.TestCase):
    def test_weekday_is_part_of_date(self):
        self.assertFalse(options.date_problem("March", "31", "2025", "Monday"))
        self.assertTrue(options.date_problem("March", "31", "2025", "Sunday"))
        self.assertTrue(options.date_problem("February", "29", "2025", None))
        self.assertFalse(options.date_problem("February", "29", None, None))
        self.assertTrue(options.date_problem("April", "31", None, "Tuesday"))
        self.assertFalse(options.date_problem("June", "10", "2025", "Tuesday"))

    def test_window_is_not_an_extra_service(self):
        old = item("U", 18, 28, prior="S", rule="S.deadline", clause=[0, 32],
                   verb=None, obj=[18, 28], core="D", risks=["multiple_deadlines"],
                   date_pending=[["deadline", 2, 5], ["deadline", 6, 11]])
        p = spec(start=12, end=28, verb=(12, 16), obj=(18, 28),
                 window=("deadline", 2, 11), core="D")
        out = decide([old], "A", p)
        self.assertEqual(out["decisions"]["service"], "No")
        self.assertEqual(out["decisions"]["explicit"], "Yes")
        self.assertEqual(len(out["trail"]), 1)
        row = out["trail"][0]
        self.assertEqual(row["window_span"], [2, 11])
        self.assertEqual(row["condition_cues"], [[2, 11]])
        self.assertEqual(decide([old], "A", p, event=False)["status"], "Check")
        for risk in ("expiry_possible", "state_past", "state_uncertain", "date_owner", "provider_change"):
            other = dict(old, risks=[risk])
            self.assertIsNone(links.bind([other], set(), "A", p, 0)[0])
            self.assertEqual(decide([other], "A", p)["status"], "Check")

    def test_old_date_does_not_remove_new_hours(self):
        old = item("S", 8, 14, entries=[["place", 21, 28]], clause=[0, 40],
                   date_pending=[["deadline", 32, 38]], review_fields=["date"], risks=["date_owner"])
        parent = deepcopy(old)
        services.combine(parent, old, ["time", 14, 20])
        services.audit("□" * 40, parent, r"□")
        revision.annotate(parent, spec(entry=("time", 14, 20)), 0, old)
        self.assertEqual(parent["entries"], [["place", 21, 28], ["time", 14, 20]])
        self.assertEqual(parent["date_pending"], [["deadline", 32, 38]])
        self.assertEqual(old["entries"], [["place", 21, 28]])
        uncertain = deepcopy(parent)
        uncertain.update(kind="U", risks=["expiry_possible"], entries=[])
        revision.annotate(uncertain, spec(entry=("time", 14, 20)), 0, old)
        self.assertEqual(uncertain["entries"], [])

    def test_compare_and_default(self):
        self.assertEqual(DEFAULT, "R11-E.1")
        for version in ("R11-E.2", "R11-E.3", "R11-E.3.1"):
            data = compare("⚑", version, "R11-E.3.1")
            self.assertEqual(set(data["by_scope"]), set(measures.SCOPES))
            self.assertEqual(analyze("⚑", version)["version"], version)
