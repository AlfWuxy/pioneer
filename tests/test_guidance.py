"""E.3 结构回归。位置、状态与元数据足以检验这些性质，无须新闻或模拟报道。"""
from copy import deepcopy
from itertools import combinations_with_replacement, product
import unittest
from unittest.mock import patch

from actiondict import DEFAULT, VERSIONS, analyze, compare
from actiondict import guidance as g, measures as m, services, relations


def item(kind, a=0, b=2, **fields):
    row = dict(kind=kind, start=a, end=b, rule=kind + ".unit", core="C",
               frame="", patterns=[], direction="do", step="k", verb=[a, a + 1],
               obj=[a + 1, b], support=[], entries=[], access="", risks=[], clause=[a, b])
    row.update(fields)
    return row


def spec(**fields):
    row = dict(start=0, end=2, operation="unit", core="C", verb=(0, 1), obj=(1, 2),
               direction="do", cue=(0, 2))
    row.update(fields)
    return row


def summarize(*rows):
    return m.summarize(list(rows), {"status": "No"})


class ScopeTests(unittest.TestCase):
    def test_all_role_combinations(self):
        # 穷举各类是否出现。公众未决不能把居民的 No 变成 Check，反向也成立。
        docs = [item("A"), item("S", entries=[["place", 0, 1]]), item("P")]
        docs += [item("U", possible=[key]) for key in "ASP"]
        docs += [item("B"), item("X"), item("R0")]
        for flags in product((0, 1), repeat=len(docs)):
            rows = [r for r, selected in zip(docs, flags) if selected]
            answer = summarize(*rows)
            a, s, p, ua, us, up = flags[:6]
            def expected(positive, unresolved):
                return "Yes" if positive else "Check" if unresolved else "No"
            self.assertEqual(answer["decisions"], dict(
                resident=expected(a or s, ua or us), any=expected(a or s or p, ua or us or up),
                service=expected(s, us), public=expected(p, up), explicit=expected(a, ua),
                resident_without_deadline_only=expected(a or s, ua or us)))
            self.assertEqual(answer["primary"], a or s)
            self.assertEqual(answer["any_guidance"], a or s or p)
            self.assertEqual(answer["n_actions"], a + s)

    def test_known_reader_unknown_role(self):
        row = item("U", possible=["P", "A"], reader_confirmed=True)
        states = summarize(row)["decisions"]
        self.assertEqual((states["resident"], states["public"], states["any"]), ("Check", "Check", "Yes"))
        self.assertEqual(summarize(item("U", possible=["A", "P"]))["any_guidance"], 0)
        for roles in ([], ["B"], ["A"], ["S", "P"]):
            with self.assertRaises(ValueError):
                summarize(item("U", possible=roles, reader_confirmed=True))

    def test_step_unavailable_and_detail_pending(self):
        one = item("A", step=None, review_fields=["recipient", "topic"])
        out = summarize(one, item("P"), item("B"))
        self.assertEqual((out["status"], out["pending_details"], out["n_actions"]), ("Yes", 1, 1))
        self.assertIsNone(out["n_steps"])
        self.assertEqual(summarize(item("A"), item("A"), item("P", step=None))["n_steps"], 1)
        self.assertEqual(summarize(item("P", step=None))["n_steps"], 0)

    def test_e2_projection_keeps_unresolved_scope(self):
        self.assertEqual(m.possible(item("U", prior="S")), {"S"})
        self.assertEqual(m.possible(item("U", prior="A")), {"A"})
        self.assertEqual(m.possible(item("U", possible=["P"])), {"P"})
        self.assertEqual(m.possible(item("X", prior="S")), set())

    def test_deadline_sensitivity(self):
        deadline = ["deadline", 0, 1]
        only = item("S", entries=[deadline])
        both = item("S", entries=[deadline, ["website", 1, 2]])
        pending = item("U", possible=["S"], entries=[deadline], risks=["expiry_possible"])
        same = "resident_without_deadline_only"
        self.assertTrue(m.deadline_only(only))
        self.assertFalse(m.deadline_only(both))
        self.assertEqual(m.decision([only, pending], same), "No")
        self.assertEqual(m.decision([both], same), "Yes")
        self.assertEqual(m.decision([only, item("U", possible=["A"])], same), "Check")
        self.assertEqual(m.decision([only, item("A")], same), "Yes")
        self.assertEqual(m.decision([pending], "resident"), "Check")
        self.assertEqual(m.decision([dict(pending, risks=["entry_link"])], same), "Check")

    def test_pairs_keep_multiplicities_and_roles(self):
        a = [item("A"), item("A"), item("P", 3, 5)]
        b = [item("S"), item("P", 3, 5)]
        d = m.compare_scopes(a, b)
        self.assertEqual(d["explicit"]["status"], ["Yes", "No"])
        self.assertEqual(d["public"]["relation"], "identical")
        self.assertEqual(d["resident"]["relation"], "partial")
        self.assertEqual(d["any"]["exact_pairs"], 2)
        self.assertEqual(d["any"]["intersecting_pairs"], 2)
        for span, label in [((0, 2), "identical"), ((1, 3), "full_overlap"), ((2, 4), "disjoint")]:
            self.assertEqual(m.compare_scopes([item("A")], [item("A", *span)])["any"]["relation"], label)

    def test_order_and_repetition_do_not_change_presence(self):
        for seq in combinations_with_replacement("ASPUX", 3):
            rows = [item(code) for code in seq]
            self.assertEqual(summarize(*rows)["decisions"], summarize(*reversed(rows + rows))["decisions"])


class EvidenceTests(unittest.TestCase):
    def test_no_upgrade_with_unresolved_prerequisite(self):
        for nominee in "ASP":
            for event, disputed, risk, pending in product((True, False), repeat=4):
                k, why = g._decision(nominee, spec(pending=pending, risk=risk), event, disputed)
                ok = event and not any((disputed, risk, pending))
                self.assertEqual(k, nominee if ok else "U")
                if ok:
                    self.assertEqual(why, "unit")
        self.assertEqual(g._decision("A", spec(audience_pending=True), True, False), ("U", "audience"))
        self.assertEqual(g._decision("A", spec(audience_pending=True), False, False), ("U", "event"))

    def test_match_requires_evidence_for_overwriting_an_action(self):
        a = item("A", 0, 5, verb=[2, 3], obj=[3, 5])
        self.assertIsNone(g._matching([a], set(), 0, 2, "A", spec()))
        self.assertEqual(g._matching([a, item("U")], set(), 0, 2, "A", spec()), 1)
        self.assertIsNone(g._matching([item("S")], set(), 0, 2, "A", spec()))
        self.assertIsNone(g._matching([item("U", prior="S")], set(), 0, 2, "A", spec()))
        self.assertIsNone(g._matching([item("A")], {0}, 0, 2, "A", spec()))
        self.assertEqual(set(g._matching([item("A"), item("A")], set(), 0, 2, "A", spec())), {0, 1})

    def test_tied_locations_cannot_create_a_new_positive(self):
        old = {"trail": [item("A"), item("A")], "status": "Yes"}
        with patch.object(g, "_proposals", return_value=iter([("A", spec())])):
            out = g.refine("□□", old)
        self.assertEqual(out["status"], "Check")
        self.assertEqual(len(out["trail"]), len(old["trail"]))
        self.assertTrue(all(r["rule"] == "U.anchor" for r in out["trail"]))
        self.assertEqual([r["kind"] for r in old["trail"]], ["A", "A"])

    def test_conflicting_signs_and_risks_are_order_invariant(self):
        for other in (spec(direction="avoid"), spec(risk=True), spec(pending=True)):
            options = [("A", spec()), ("A", other)]
            outputs = []
            for pair in (options, options[::-1]):
                with patch.object(g, "_proposals", return_value=iter(pair)):
                    result = g.refine("□□", dict(trail=[], status="No"))
                    outputs.append(result)
                    self.assertEqual(result["status"], "Check")
                    self.assertEqual(len(result["trail"]), 1)
            self.assertEqual(*outputs)
            if other["direction"] == "avoid":
                self.assertEqual(outputs[0]["trail"][0]["direction"], "pending")

    def test_service_does_not_overwrite_resident(self):
        old = item("A")
        for who, cand in (("S", spec(verb=None)), ("P", spec(core="other"))):
            self.assertIsNone(g._matching([old], set(), 0, 2, who, cand))
        old = item("P", 3, 5, verb=None, clause=[0, 5])
        self.assertIsNone(g._matching([old], set(), 0, 2, "P", spec(verb=None)))

    def test_match_uses_actual_verb(self):
        different = item("A", verb=[0, 1], obj=[1, 2])
        p = spec(verb=(1, 2), obj=(2, 3), end=3, core="Z")
        self.assertIsNone(g._matching([different], set(), 0, 3, "A", p))
        self.assertEqual(g._matching([dict(different, verb=[1, 2])], set(), 0, 3, "A", p), 0)

    def test_same_item_withdrawal_survives_new_trigger(self):
        for block in ("N1.next", "1f.corrected", "1f.block", "1f.revoked", "1f.waived"):
            old = item("X", rule="keep.X", prior_rule=block, support=[[3, 5]])
            before = dict(trail=[old], status="No")
            self.assertEqual(g._prior_veto([old], spec(), 0), "exclude")
            with patch.object(g, "_proposals", side_effect=[[("A", spec())], []]):
                after = g.refine("□□\n□□", before)
            self.assertEqual(after["status"], "No")
            self.assertEqual([r["support"] for r in after["trail"]], [[[3, 5]]])
            self.assertEqual(g._prior_veto([old], spec(), 3), "")

    def test_prior_role_or_time_doubt(self):
        prior = item("U", rule="R.time_check", support=[[3, 5]])
        self.assertEqual(g._prior_veto([prior], spec(), 0), "review")
        with patch.object(g, "_proposals", side_effect=[[("A", spec())], []]):
            after = g.refine("□□\n□□", dict(trail=[prior], status="Check"))
        self.assertEqual(after["trail"][0]["rule"], "U.prior_scope")
        self.assertEqual(after["trail"][0]["support"], [[3, 5]])

    def test_new_action_keeps_offsets_and_no_old_identity(self):
        prior = item("U", 11, 13, frame="F048", patterns=["p"], core="prior")
        row = g._new_evidence("A", spec(issues=[(2, 3)], recipient_span=(3, 4)), "A", "unit", 11,
                              "□□□□", prior)
        self.assertEqual(row["verb"], [11, 12])
        self.assertEqual(row["obj"], [12, 13])
        self.assertEqual(row["issues"], [[13, 14]])
        self.assertEqual(row["recipient_span"], [14, 15])
        self.assertEqual((row["step"], row["frame"], row["patterns"]), (None, "", []))

    def test_article_and_old_state_do_not_alias(self):
        prior = {"trail": [item("P", patterns=["p"])], "status": "No"}
        check = deepcopy(prior)
        after = g.refine("□□", prior)
        row = after["trail"][0]
        self.assertEqual((row["e2"]["kind"], row["e2_index"]), ("P", 0))
        row["patterns"].clear()
        row["e2"]["patterns"].clear()
        self.assertEqual(prior, check)

    def test_noun_in_service_is_not_an_independent_household_task(self):
        parent = item("S", 0, 8, operation="pet_pickup", obj=[0, 8], entries=[["time", 6, 8]])
        child = item("U", 3, 6, verb=None, obj=None, prior_rule="U4")
        unsolved = item("U", 9, 12, verb=None, obj=None, prior_rule="U4")
        relations.qualify("□" * 12, 0, [parent, child, unsolved])
        self.assertEqual((child["rule"], unsolved["kind"]), ("X.embedded_object", "U"))
        self.assertEqual(summarize(parent, child)["decisions"]["explicit"], "No")

    def test_nested_professional_task_does_not_count_as_resident_step(self):
        parent = item("A", 0, 8, operation="hire_testing", obj=[3, 8])
        child, next_one = item("A", 4, 8), item("A", 8, 10)
        group = [parent, child, next_one]
        relations.qualify("□" * 10, 0, group)
        self.assertEqual(child["rule"], "X.embedded_task")
        self.assertEqual(summarize(*group)["n_actions"], 2)

    def test_entry_alone_cannot_cancel_expiry(self):
        old = item("U", prior="S", entries=[["deadline", 0, 1]], risks=["expiry_possible"])
        added = item("S", step=None)
        services.combine(added, old, ["place", 1, 2])
        self.assertEqual(added["kind"], "U")
        self.assertEqual(added["possible"], ["S"])
        self.assertEqual(len(added["entries"]), 2)
        self.assertEqual(len(old["entries"]), 1)

    def test_uncertain_date_does_not_cancel_place(self):
        for risk in ("deadline_link", "time_link", "date_owner", "multiple_deadlines", "state_past"):
            row = item("S", risks=[risk], entries=[["deadline", 0, 1], ["place", 1, 2]])
            services.audit("□□", row, r"□")
            if risk == "state_past":
                self.assertEqual((row["kind"], row["review_fields"]), ("U", ["service_status"]))
            else:
                self.assertEqual((row["kind"], row["review_fields"]), ("S", ["date"]))
                self.assertEqual(row["entries"], [["place", 1, 2]])
                self.assertEqual(row["date_pending"], [["deadline", 0, 1]])

    def test_all_nonsemantic_inputs(self):
        self.assertEqual(DEFAULT, "R11-E.1")
        self.assertEqual(VERSIONS[VERSIONS.index("R11-E.3"):],
                         ("R11-E.3", "R11-E.3.1", "R11-E.3.2", "R11-E.3.3", "R11-E.3.4", "R11-E.3.5", "R11-E.3.6", "R11-E.3.7", "R11-E.3.8"))
        for bad in (None, [], "", "\n \t"):
            with self.assertRaises(ValueError):
                analyze(bad, "R11-E.3")
        for s in ("□□", "■;\n□", "■ ; □; ◇", "αβ;\tγδ. ■", "■;□! ꕥ", "□\r\n\r\n◇"):
            before = analyze(s, "R11-E.2")
            after = analyze(s, "R11-E.3")
            self.assertEqual(before, analyze(s, "R11-E.2"))
            self.assertEqual(after["status"], "No")
            both = compare(s, "R11-E.2", "R11-E.3")
            self.assertEqual(both["by_scope"]["any"]["status"], ["No", "No"])
            self.assertNotIn("by_scope", compare(s, "R11", "R11-E.2"))

    def test_rule_keys_unique(self):
        keys = [r.key for r in relations._RULES]
        self.assertEqual(len(keys), len(set(keys)))


if __name__ == "__main__":
    unittest.main()
