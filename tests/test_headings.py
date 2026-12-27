"""只用公开机构词形、排版变体和坐标检查。材料出处与项目判断见 docs/headings.md。"""
from copy import deepcopy
from itertools import product
from pathlib import Path
import unittest
from unittest.mock import patch

from actiondict import DEFAULT, SCOPED_VERSIONS, VERSIONS, analyze, compare, headings
from actiondict.participation import SERVE
from tests.test_guidance import item

NEW, OLD = "R11-E.3.6", "R11-E.3.5"


def marked(term, version=NEW):
    # 单独固定事件已知这一条件，检查版式或词形能否误触发。没有构造报道。
    with patch.object(headings.options, "CITY_IMPACT") as gate:
        gate.search.return_value = True
        return analyze(term, version)


def old_item(**fields):
    attrs = dict(rule="U.public_link", core=SERVE, prior="P", possible=["P"], verb=[4, 6], obj=[17, 20])
    return item("U", 4, 20, **dict(attrs, **fields))


def parent(**fields):
    attrs = dict(verb=[11, 13], obj=[14, 25], referent_span=[17, 25], condition_cues=[[1, 9]])
    return item("P", 11, 25, **dict(attrs, **fields))


class OnlyHeading(unittest.TestCase):
    def test_typed_markers(self):
        for prefix, stem, suffix in product(
                ("", "• ", "—", " * ", "2)", "2.", "2) • ", "　1) "),
                ("Volunteer", "DONATE", "Volunteer/Donate", "Volunteer Interest Form"), ("", ":", "  ")):
            token = prefix + stem + suffix
            self.assertTrue(headings.label(token), token)
            self.assertFalse(marked(token)["public"], token)

    def test_formatting_keeps_coordinates(self):
        s = "• “Volunteer” / “Donate”"
        r = next(row for row in marked(s)["trail"] if row["rule"] == "U.heading")
        self.assertEqual(s[slice(*r["verb"])], "Volunteer")
        self.assertEqual(r["possible"], ["P"])
        self.assertIsNone(r["step"])

    def test_each_member_separately(self):
        for s in ("“volunteer” / “donate”", "**Donate**", "*Volunteer*", "Volunteer | Donate",
                  "Volunteer interest form & Donate", "Volunteer Interest Form / Volunteer Registration Form",
                  "Volunteer Interest Form for Mask Bloc LA"):
            self.assertTrue(headings.label(s))
            self.assertFalse(marked(s)["public"])

    def test_horizontal_layout(self):
        for space in (" ", "  ", "\t", "\u00a0", " \t "):
            term = space.join("Volunteer Interest Form".split())
            self.assertTrue(headings.label(term))
            self.assertFalse(marked(term)["public"])
        self.assertFalse(headings.label("Volunteer\nInterest Form"))

    def test_no_empty_member_or_added_word(self):
        for token in ("", "*", "/", "Volunteer |", "Volunteer::/::", "Volunteer & ◇", "◇ | Donate",
                      "Donate!", "Volunteer.", "Donate Now!", "Please Donate", "Do not donate",
                      "Volunteer or donate", "Donate to our THRIFT STORE"):
            self.assertFalse(headings.label(token), token)

    def test_explicit_invitation_and_prohibition(self):
        for s in ("Donate Now!", "Please Donate", "Do not donate", "Donate to our THRIFT STORE"):
            before, after = marked(s, OLD), marked(s)
            self.assertEqual(dict(before, version=NEW), after)
            self.assertTrue(after["public"])

    def test_known_prior_difference(self):
        for term in ("• Volunteer", "1) Donate", "Volunteer Interest Form"):
            self.assertEqual(marked(term, OLD)["decisions"]["public"], "Yes")
            out = marked(term)
            self.assertEqual([out["decisions"][s] for s in ("public", "any", "resident")],
                             ["Check", "Check", "No"])

    def test_missing_event_reason_has_priority(self):
        r = next(r for r in analyze("Volunteer", NEW)["trail"] if r["kind"] == "U")
        self.assertEqual(r["rule"], "U.event")


class Offer(unittest.TestCase):
    def test_direct_registration(self):
        s = "Individuals and groups can sign up to volunteer for Eaton Fire recovery"
        r, = [r for r in analyze(s, NEW)["trail"] if r["kind"] == "P"]
        self.assertEqual((r["operation"], r["core"]), ("register_volunteer", SERVE))
        self.assertEqual(s[slice(*r["purpose_span"])], "Eaton Fire recovery")
        self.assertEqual(s[slice(*r["verb"])], "sign up")
        self.assertEqual(s[slice(*r["obj"])], "volunteer")
        self.assertIsNone(r["step"])

    def test_same_verb_is_not_a_second_task(self):
        result = analyze("sign up to volunteer for Eaton Fire recovery", NEW)
        self.assertEqual([r.get("operation") for r in result["trail"] if r["kind"] == "P"],
                         ["register_volunteer"])
        self.assertTrue(result["any_guidance"])
        self.assertFalse(result["primary"])

    def test_form_is_a_method(self):
        s = "Use this form to sign up to volunteer through DSA-LA for various Wildfire Emergency Efforts"
        p, = headings._specific(s)
        self.assertEqual(s[slice(*p["route_verb"])], "Use")
        self.assertEqual(s[slice(*p["route_target"])], "this form")
        self.assertEqual(s[slice(*p["method"])], "through DSA-LA")
        self.assertEqual(p["operation"], "register_volunteer")
        self.assertFalse(analyze(s, NEW)["public"])

    def test_interest_vs_subscription(self):
        for phrase, op in (("add your name to our Volunteer Interest List", "register_volunteer_interest"),
                           ("Sign up to regularly receive volunteer opportunities", "subscribe_volunteer_notices"),
                           ("Complete the Advisory Task Force Volunteer Interest Form at pali411.com.",
                            "register_volunteer_interest")):
            result = marked(phrase)
            row, = [r for r in result["trail"] if r.get("operation") == op]
            self.assertEqual(row["rule"], "U.participation_purpose")
            self.assertEqual(row["possible"], ["P"])
            self.assertEqual(result["decisions"]["any"], "Check")
            self.assertEqual(result["decisions"]["resident"], "No")

    def test_name_alone_is_not_a_request(self):
        for s in ("Volunteer Interest Form", "Volunteer Interest List", "add your name to our contact list",
                  "Volunteer Opportunities", "volunteers receive instructions", "interest form"):
            self.assertEqual(list(headings._specific(s)), [])

    def test_other_place_or_purpose_cannot_resolve_scope(self):
        for other in ("recovery", "economic recovery", "Los Angeles", "/recovery/", "fire relief"):
            s = other + "; ◇; ◆"
            a = s.index("◆")
            r = item("P", a, a+1, obj=[a, a+1], operation="register_volunteer_interest")
            with patch.object(headings.focus, "review"):
                headings.review(s, "◆", a, [r])
            self.assertEqual(r["rule"], "U.participation_purpose")

    def test_local_object_span_only(self):
        for op in ("register_volunteer_interest", "subscribe_volunteer_notices"):
            s = "◇ Fire Relief ◆"
            r = item("P", 0, len(s), operation=op, obj=[2, 13])
            with patch.object(headings.focus, "review"):
                headings.review(s, s, 0, [r])
            self.assertEqual((r["kind"], r["scope_source"], r["step"]), ("P", [2, 13], None))

    def test_conflicts_survive_review(self):
        for why in ("event", "scope", "prior_scope", "audience", "direction_scope"):
            r = old_item(rule="U." + why, operation="register_volunteer_interest")
            before = deepcopy(r)
            with patch.object(headings.focus, "review"):
                headings.review("◇", "◇", 0, [r])
            self.assertEqual(r, before)


class Condition(unittest.TestCase):
    def test_only_one_old_cue_explained(self):
        r = old_item()
        headings._condition([r], parent())
        self.assertEqual((r["rule"], r["scope_source"], r["step"]), ("X.condition_only", [1, 9], None))
        self.assertNotIn("possible", r)

    def test_separate_evidence_untouched(self):
        attrs = [{"obj": [14, 16]}, {"verb": [8, 10]}, {"possible": ["A", "P"]},
                 {"direction": "avoid"}, {"prior": "A"}, {"rule": "U.prior_scope"}]
        for key in ("support", "risks", "entries", "date_pending", "alternatives", "review_fields"):
            attrs.append({key: ["flag"]})
        for fields in attrs:
            r = old_item(**fields)
            old = deepcopy(r)
            headings._condition([r], parent())
            self.assertEqual(r, old)

    def test_more_than_one_relation(self):
        for records, row in (([old_item(), old_item()], parent()),
                             ([old_item()], parent(condition_cues=[])),
                             ([old_item()], parent(condition_cues=[[1, 9], [4, 6]]))):
            old = deepcopy(records)
            headings._condition(records, row)
            self.assertEqual(records, old)


class Version(unittest.TestCase):
    def test_compare_invocations(self):
        self.assertIn(NEW, SCOPED_VERSIONS)
        self.assertEqual(DEFAULT, "R11-E.1")
        for other in VERSIONS:
            for pair in ((NEW, other), (other, NEW)):
                self.assertEqual("by_scope" in compare("◇", *pair),
                                 other in SCOPED_VERSIONS or other == "R11-E.2")

    def test_documentation(self):
        md = (Path(__file__).resolve().parents[1] / "docs" / "headings.md").read_text(encoding="utf-8")
        for key in ("U.heading", "register_volunteer_interest", "subscribe_volunteer_notices",
                    "register_volunteer", "U.participation_purpose", "X.condition_only"):
            self.assertIn(chr(96) + key + chr(96), md)


if __name__ == "__main__":
    unittest.main()
