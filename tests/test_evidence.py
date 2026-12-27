"""以结构化证据检验 E.3.2 的保留、合并和冲突处理。无需新闻内容。"""
from copy import deepcopy
from itertools import permutations, product
import unittest
from unittest.mock import patch

from actiondict import DEFAULT, VERSIONS, analyze, compare, evidence, guidance, measures, participation
from tests.test_guidance import item, spec


def groups(choices):
    return list(guidance._unique(evidence.combine(choices)))


def public(**fields):
    return dict(spec(core=participation.GIVE, operation="donate", obj=None), **fields)


def run_structured(old, choices, event=True):
    base = deepcopy(old)
    engine, lexicon = guidance.modern.review_context()
    with patch.object(evidence, "candidates", return_value=evidence.combine(choices)):
        extra = guidance._audit_sentence("◇" * 80, (0, 80), old, base, event, engine, lexicon, revision=evidence)
    return measures.summarize(base + extra, {"status": "No"})


class EvidenceTests(unittest.TestCase):
    def test_application_window_is_evidence_for_one_action(self):
        direct = spec(operation="apply_fema", core="K-R06-01", start=10, end=25, verb=(10, 19), obj=(20, 25))
        dated = dict(direct, operation="application_window", window=("opening", 2, 5),
                     context=(6, 9), verb=(10, 15))
        original = deepcopy([direct, dated])
        for order in permutations([direct, dated]):
            out = run_structured([], [("A", q) for q in order])
            self.assertEqual(out["n_actions"], 1)
            self.assertEqual(out["trail"][0]["window_span"], [2, 5])
            self.assertEqual(out["trail"][0]["operation"], "application_window")
            self.assertEqual(out["trail"][0]["context"], [6, 9])
        self.assertEqual([direct, dated], original)
        for change in (dict(direction="avoid"), dict(obj=(19, 25)), dict(verb=(11, 19)), dict(core=None)):
            out = run_structured([], [("A", dated), ("A", dict(direct, **change))])
            self.assertEqual(out["decisions"]["any"], "Check")

    def test_merge_does_not_drop_doubt_or_review_fields(self):
        for field in ("risk", "pending", "audience_pending"):
            left = public(**{field: True}, review_fields=["time"])
            right = public(route_verb=(18, 20), route_target=(22, 24), review_fields=["place"])
            for records in permutations([left, right]):
                group = groups([("P", x) for x in records])
                self.assertEqual(len(group), 1)
                p = group[0][1]
                self.assertTrue(p[field])
                self.assertEqual(p["review_fields"], ["place", "time"])
                self.assertEqual(p["route_target"], (22, 24))

    def test_shared_route_cannot_overwrite_other_action(self):
        first = public()
        route = dict(first, route_verb=(9, 10), route_target=(11, 20))
        second = dict(route, core=participation.SERVE, operation="volunteer", start=4, end=8, verb=(4, 8))
        for order in permutations([first, second, route]):
            out = run_structured([], [("P", p) for p in order])
            self.assertEqual([r.get("route_target") for r in out["trail"]], [[11, 20], [11, 20]])
            self.assertEqual([r["start"] for r in out["trail"]], [0, 4])
            self.assertEqual(out["decisions"]["public"], "Yes")
            self.assertEqual(out["decisions"]["any"], "Yes")
            self.assertEqual(out["decisions"]["resident"], "No")

    def test_different_targets_remain_open(self):
        for name in ("route_target", "obj", "acceptance"):
            a = public(**{name: (6, 7)})
            b = public(**{name: (8, 9)})
            for order in permutations([a, b]):
                out = run_structured([], [("P", p) for p in order])
                self.assertEqual(out["decisions"]["public"], "Check")
                self.assertEqual(out["decisions"]["any"], "Check")
                self.assertIn(name, out["trail"][0]["review_fields"])
                self.assertFalse(out["trail"][0].get(name))
                self.assertEqual(out["trail"][0]["support"], [[6, 7], [8, 9]])

    def test_distinct_verbs_do_not_hide_an_object_conflict(self):
        first = public(start=2, end=10, cue=(1, 28), verb=(2, 9), obj=(14, 18))
        second = dict(first, verb=(5, 10), obj=(24, 28))
        for order in permutations([first, second]):
            result = run_structured([], [("P", p) for p in order])
            self.assertEqual(result["decisions"]["any"], "Check")
            self.assertEqual(result["trail"][0]["support"], [[2, 9], [5, 10], [14, 18], [24, 28]])

    def test_link_to_registration_requires_complete_overlap(self):
        p = public(operation="donation_interest", registration_role=True)
        prior = item("U", rule="R.locate", core="OTHER", obj=None, verb=None)
        out = run_structured([prior], [("P", p)])
        self.assertEqual(len(out["trail"]), 1)
        self.assertEqual(out["decisions"]["resident"], "No")
        self.assertEqual(out["decisions"]["public"], "Yes")
        for change in (dict(end=3, clause=[0, 3]), dict(support=[[12, 17]]), dict(rule="R.time_check")):
            out = run_structured([dict(prior, **change)], [("P", p)])
            self.assertEqual(out["decisions"]["resident"], "Check")

    def test_review_keeps_complementary_evidence_and_all_uncertainties(self):
        first = public(route_target=(10, 14), review_fields=["time"])
        second = public(route_target=(16, 20), review_fields=["place"], restrictions=[(23, 26)])
        outcomes = []
        for order in permutations([first, second]):
            result = run_structured([], [("P", p) for p in order])
            row = result["trail"][0]
            self.assertEqual(row["review_fields"], ["place", "route_target", "time"])
            self.assertEqual(row["condition_cues"], [[23, 26]])
            outcomes.append(row)
        self.assertEqual(outcomes[0], outcomes[1])

    def test_competing_application_objects_and_dates(self):
        first = spec(start=0, end=10, verb=(0, 2), obj=(3, 4), operation="application_window",
                     window=("opening", 15, 19), core="K-R06-01")
        second = dict(first, window=("deadline", 23, 26), obj=(5, 10))
        for order in permutations([first, second]):
            out = run_structured([], [("A", p) for p in order])
            self.assertEqual(out["status"], "Check")
            self.assertEqual(out["trail"][0]["support"], [[3, 4], [5, 10], [15, 19], [23, 26]])
            self.assertEqual(out["trail"][0]["review_fields"], ["obj", "window"])

    def test_information_and_route_overlap_keeps_action_and_holds_channel(self):
        info = public(information=[(8, 13)])
        for loc in ((8, 13), (8, 11), (10, 15)):
            route = public(route_target=loc, route_verb=(5, 7))
            row = run_structured([], [("P", info), ("P", route)])["trail"][0]
            self.assertEqual(row["kind"], "P")
            self.assertEqual(row["information"], [[8, 13]])
            self.assertFalse(row.get("route_target"))
            self.assertEqual(row["review_fields"], ["channel_purpose"])

    def test_nominal_acceptance_keeps_competing_conditions(self):
        p = public(verb=None, obj=(0, 2), acceptance=(6, 11))
        q = dict(p, acceptance=(16, 20))
        result = run_structured([], [("P", p), ("P", q)])
        self.assertEqual(result["decisions"]["any"], "Check")
        self.assertEqual(result["trail"][0]["support"], [[6, 11], [16, 20]])
        self.assertFalse(result["trail"][0].get("acceptance"))

    def test_information_cannot_become_transaction_channel(self):
        p = public(information=[(8, 12), (16, 22)], review_fields=["channel_purpose"])
        for event in [True, False]:
            row = run_structured([], [("P", p)], event)["trail"][0]
            self.assertEqual(row["kind"], "P" if event else "U")
            self.assertFalse(row.get("route_target"))
            self.assertEqual(row["information"], [[8, 12], [16, 22]])

    def test_offset_for_recipient_and_restrictions(self):
        p = public(acceptance=(6, 9), restrictions=[(1, 2), (3, 5)], information=[(14, 19)])
        row = dict(condition_cues=[[6, 7]])
        evidence.annotate(row, p, 5, None)
        self.assertEqual(row["condition_cues"], [[6, 7], [8, 10]])
        self.assertEqual(row["information"], [[19, 24]])
        self.assertEqual(row["acceptance"], [11, 14])

    def test_the_full_condition_replaces_the_same_prefix_only(self):
        for b in (4, 14):
            row = dict(condition_cues=[[3, b], [17, 21]])
            evidence.annotate(row, public(scope_if=(1, 10)), 2, None)
            self.assertEqual(row["condition_cues"], [[3, 12], [17, 21]])

    def test_tie_retains_all_relevant_scopes_without_promoting(self):
        old = [item("U", possible=["S"]), item("U", possible=["A"])]
        for order in permutations([("P", public()), ("A", spec())]):
            out = run_structured(old, order)
            self.assertEqual(out["decisions"]["any"], "Check")
            self.assertEqual(out["decisions"]["public"], "Check")
            self.assertEqual(out["decisions"]["service"], "Check")
            self.assertEqual(out["trail"][0]["possible"], ["A", "P", "S"])
            self.assertTrue(all(r["rule"] == "U.anchor" for r in out["trail"]))

    def test_different_directions_and_roles_are_not_aliases(self):
        for role, direction in product(["A", "P"], ["do", "avoid"]):
            other = public(direction=direction)
            out = run_structured([], [("P", public()), (role, other)])
            expected = "Yes" if (role, direction) == ("P", "do") else "Check"
            self.assertEqual(out["decisions"]["any"], expected)

    def test_uncertain_registration_only_requests_review(self):
        p = spec(operation="registration", core=None, pending=True, review_fields=["service_reference"])
        out = run_structured([], [("A", p)])
        self.assertEqual(out["decisions"]["resident"], "Check")
        self.assertEqual(out["decisions"]["service"], "No")
        self.assertEqual(out["decisions"]["public"], "No")
        self.assertEqual(out["n_actions"], 0)

    def test_scopes_on_each_prior_version(self):
        self.assertEqual(DEFAULT, "R11-E.1")
        current = "R11-E.3.2"
        self.assertIn(current, VERSIONS)
        for previous in VERSIONS[VERSIONS.index("R11-E.2"):VERSIONS.index(current)+1]:
            self.assertEqual(analyze("◇", previous)["version"], previous)
            for pair in ((previous, current), (current, previous)):
                out = compare("◇", *pair)
                self.assertEqual(set(out["by_scope"]), set(measures.SCOPES))
                self.assertTrue(all(r["status"] == ["No", "No"] for r in out["by_scope"].values()))
