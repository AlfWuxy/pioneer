"""只用结构字段检验两项决定。临时样本没有新闻语义。"""
from copy import deepcopy
from itertools import product
import unittest

from actiondict.boundaries import complaint_policy, refine, service_policy


class BoundaryTest(unittest.TestCase):
    def test_complaint_requires_three_facts(self):
        for who, direction, issue, missing in product([True, False, None], repeat=4):
            hit = complaint_policy(resident=who, directed=direction, fire_loss_issue=issue,
                                   recipient_missing=missing)
            if who and direction and issue and missing:
                self.assertEqual(hit, dict(kind="A", topic="pending", recipient="pending"))
            else:
                self.assertIsNone(hit)

    def test_address_resolves_only_local_date_ambiguity(self):
        for reason in ("time_link", "deadline_link", "date_owner", "multiple_deadlines"):
            self.assertEqual(service_policy("U", [reason], place_independent=True), ("S", ["date"]))
            self.assertEqual(service_policy("U", [reason], place_independent=False), ("U", ["date"]))
        self.assertEqual(service_policy("S", [], place_independent=False), ("S", []))

    def test_global_conflicts_win(self):
        for reason in ("state_past", "state_uncertain", "expiry_possible", "audience_link",
                       "bad_support", "scope_conflict", "entry_link", "missing_entry"):
            result, _ = service_policy("S", ["date_owner", reason], place_independent=True)
            self.assertEqual(result, "U")

    def test_dates_quarantined_while_address_survives(self):
        row = dict(kind="U", prior="S", entries=[["place", 0, 1], ["deadline", 1, 2]],
                   risks=["deadline_link"], clause=[0, 2], support=[], start=0, end=1,
                   core="k", rule="s", direction="do", access="place|deadline")
        baseline = dict(status="Check", trail=[row])
        copy = deepcopy(baseline)
        result = refine("◇□", baseline)
        self.assertEqual(copy, baseline)
        self.assertEqual((result["status"], result["n_actions"], result["n_steps"]), ("Yes", 1, None))
        self.assertEqual(result["trail"][0]["entries"], [["place", 0, 1]])
        self.assertEqual(result["trail"][0]["date_pending"], [["deadline", 1, 2]])
        self.assertEqual(result["trail"][0]["e1_kind"], "U")

    def test_service_uncertain_another_action_can_stand(self):
        service = dict(kind="S", prior="S", entries=[["place", 0, 1]], risks=["expiry_possible"],
                       clause=[0, 2], support=[], start=0, end=1, core="k", rule="s", direction="do")
        action = dict(kind="A", prior="A", clause=[2, 3], support=[], start=2, end=3,
                      core="a", step="s1", rule="a", direction="do")
        self.assertEqual(refine("□◇", dict(status="Yes", trail=[service]))["status"], "Check")
        result = refine("□◇◆", dict(status="Yes", trail=[service, action]))
        self.assertEqual(result["status"], "Yes")
        self.assertEqual(result["uncertain"], 1)
        self.assertEqual(result["n_actions"], 1)
