"""E.3.8 的局部词形、模式约束与坐标。号码是占位符，不用于联络。"""
from copy import deepcopy
from pathlib import Path
import unittest
from unittest.mock import patch

from actiondict import DEFAULT, VERSIONS, analyze, compare, contact as c
from tests.test_guidance import item


OLD, NEW = "R11-E.3.7", "R11-E.3.8"
ONE, TWO = "000-000-0000", "000-000-0001"
FRONT = "Residents can get 24/7 support by calling the CalHOPE Warm Line at " + ONE
NEXT = "or calling or texting the Disaster Distress Helpline at " + TWO
SENTENCE = FRONT + "; " + NEXT


def pos(s, t, offset=0):
    i = offset+s.index(t)
    return [i, i+len(t)]


def pair(s=SENTENCE):
    head = s.split(";")[0]
    start = s.index("or calling")
    first = item("U", *pos(s, "Warm Line"), rule="S.entry", prior_rule="3d", core="K-R10-01",
                 obj=pos(s, "Warm Line"), verb=None, clause=[0, len(head)], risks=["time_link"],
                 entries=[["phone", *pos(head, ONE)]], review_fields=["date"], possible=["S"])
    last = item("X", *pos(s, "Disaster Distress"), rule="keep.X", prior_rule="1f", core="K-R10-01",
                obj=None, verb=None, clause=[start, len(s)])
    return [first, last]


def process(s, rows, event=True):
    with patch.object(c, "_event", return_value=event):
        c.review_group(s, rows)
    return rows


class SharedSupport(unittest.TestCase):
    def test_method_targets_and_shared_hours(self):
        a, b = process(SENTENCE, pair())
        for r, number in ((a, ONE), (b, TWO)):
            self.assertEqual((r["kind"], r["rule"]), ("A", "A.contact_support"))
            self.assertEqual(r["route_target"], pos(SENTENCE, number))
            self.assertEqual(r["availability_span"], pos(FRONT, "24/7"))
            self.assertEqual(r["context"], pos(FRONT, "Residents"))
            self.assertFalse(r["entries"] or r["risks"])
            for k in ("possible", "date_pending", "review_fields"):
                self.assertNotIn(k, r)
            self.assertIsNone(r["step"])
        self.assertEqual(a["access"], "phone")
        self.assertEqual(b["access"], "phone|text")
        self.assertEqual([SENTENCE[u:v] for _, u, v in b["contact_methods"]], ["calling", "texting"])
        self.assertEqual(b["support"], [[0, FRONT.index("calling")]])

    def test_missing_prior_does_not_lend_authority(self):
        a,b = pair()
        for group in ([a], [b], [a,a,b], [a,b,b], [a,b,item("X", 0, 1)]):
            before = deepcopy(group)
            process(SENTENCE, group)
            self.assertEqual(group, before)
        self.assertEqual(process(SENTENCE, pair(), False), pair())

    def test_group_requires_all_prior_decisions(self):
        for index in (0, 1):
            for update in (dict(direction="avoid"), dict(prior_rule="1f.revoked"), dict(rule="R.conflict"),
                           dict(operation="unit"), dict(alternatives=[["A", "unit"]]), dict(obj=[0, 1]),
                           dict(date_pending=[["time", 0, 1]]), dict(support=[[1, 2]]), dict(risks=["state_past"]),
                           dict(review_fields=["service_status"]), dict(candidate_span=[0, 2])):
                rows = pair()
                rows[index].update(update)
                before = deepcopy(rows)
                self.assertEqual(process(SENTENCE, rows), before)

    def test_duplicate_group(self):
        for tail in (NEXT.replace(TWO, ONE), NEXT.replace(TWO, "+1 000 000 0000"),
                     NEXT.replace("Disaster Distress Helpline", "CalHOPE Warm Line"),
                     NEXT.replace("texting", "calling")):
            s = FRONT + "; " + tail
            rows = pair()
            rows[1].update(clause=[len(FRONT)+2, len(s)], start=s.index("or calling"),
                           end=s.index("or calling")+11)
            before = deepcopy(rows)
            self.assertEqual(process(s, rows), before)

    def test_sentence_or_unmatched_middle(self):
        for sep in ("; ; ", ";; ", ". ", ";\n", "; □; ", "; instead ", "; but "):
            s = FRONT + sep + NEXT
            rows = pair(s)
            self.assertEqual(process(s, rows), pair(s))

    def test_offset_integrity(self):
        prefix = "🔥◇\n"
        n = len(prefix)
        rows = pair()
        for r in rows:
            for k in ("start","end"):
                r[k] += n
            for k in ("obj","clause"):
                if r.get(k):
                    r[k] = [i+n for i in r[k]]
            r["entries"] = [[k, x+n, y+n] for k, x, y in r["entries"]]
        a,b = process(prefix+SENTENCE, rows)
        self.assertEqual(b["support"], [[n, n+FRONT.index("calling")]])
        self.assertEqual(a["route_target"], pos(prefix+SENTENCE, ONE))

    def test_unrelated_phone_and_short_codes(self):
        for value in (ONE, "+1 (000) 000-0001", "000-000-HOPE (4673)"):
            self.assertTrue(c._number(value))
        for value in ("", "211", "2-1-1", "911", "988", "000-000-HOPE", "000-000-HOPE (0000)",
                      "000-000-HEKP (0000)", ONE+"1", ONE+" extension"):
            self.assertFalse(c._number(value))


class SpecificContact(unittest.TestCase):
    agency = "Call the California Department of Insurance Hotline for help at "+ONE

    def contact(self, s=None):
        s = self.agency if s is None else s
        return item("A", 0, len(s), rule="A.link", prior_rule="A.syntax", core="K-R05-05",
                    clause=[0,len(s)], verb=pos(s,"Call"), obj=pos(s,"California Department of Insurance"))

    def apply(self, s, rows, event=True):
        with patch.object(c.access,"review"), patch.object(c,"_event",return_value=event):
            c.review(s, s, 0, rows)

    def test_inquiry_not_inferred_as_complaint(self):
        r = self.contact()
        self.apply(self.agency, [r])
        self.assertEqual(r["operation"], "contact_program")
        self.assertIsNone(r["core"])
        self.assertEqual(r["recipient_span"], pos(self.agency, "California Department of Insurance Hotline"))
        self.assertEqual(r["route_target"], pos(self.agency,ONE))
        self.assertEqual(r["access"], "phone")

    def test_disputed_or_different_recipient(self):
        for diff in (dict(support=[[0,1]]), dict(obj=[0,4]), dict(review_fields=["audience"]),
                     dict(direction="avoid"), dict(prior_rule="1f.closed"), dict(prior_rule="1f.revoked"),
                     dict(prior_rule="1f.waived"), dict(risks=["time_link"]), dict(operation="unit")):
            r = self.contact()
            r.update(diff)
            before = deepcopy(r)
            self.apply(self.agency, [r])
            self.assertEqual(before, r)
        a = self.contact()
        b = dict(self.contact(), kind="U", rule="U.speech_or_channel")
        before = deepcopy([a,b])
        self.apply(self.agency,[a,b])
        self.assertEqual(before,[a,b])

    def test_negation_and_project(self):
        for s in ("Do not "+self.agency, self.agency+"?", self.agency+" or "+TWO, "Reporters: "+self.agency):
            self.assertFalse(c._AGENCY.fullmatch(s))
        r = self.contact()
        self.apply(self.agency,[r],False)
        self.assertEqual(self.contact(), r)

    def test_old_condition_is_preserved(self):
        s = ("Once 30 days or more have passed since you filed your insurance claim, and you have not received "
             "your settlement, please contact the FEMA helpline at "+ONE)
        r = item("A",s.index("contact"),len(s),rule="A.link",prior_rule="A.syntax",
                 verb=pos(s,"contact"),obj=pos(s,ONE),clause=[s.index("please"),len(s)],core="K-R06-01")
        self.apply(s,[r])
        self.assertEqual(r["condition_cues"],[[0,s.index(", please")]])
        self.assertEqual(r["operation"],"contact_program")
        self.assertIsNone(r["core"])

    def test_property_contact(self):
        s = "For questions or to submit an M&C claim, please call "+ONE+"."
        r = item("X",s.index("please"),len(s)-1,rule="R.unlinked",prior_rule="U5",
                 verb=None,obj=None,core="OTHER")
        self.apply(s,[r])
        self.assertEqual(r["purpose_span"],[0,s.index(",")])
        self.assertEqual(r["operation"],"property_claim_inquiry")
        self.assertIsNone(r["core"])

    def test_ambiguous_service_hours_only(self):
        s = "Contact the Debris Removal Hotline at "+ONE+" (Mon."
        r = item("U",0,s.index(" at"),rule="R.source_scope",frame="F045",core="K-R04-03",
                 verb=[0,7],obj=pos(s,"Removal Hotline"),possible=["A"])
        self.apply(s,[r])
        self.assertEqual((r["kind"],r["review_fields"]),("A",["hours"]))
        self.assertNotIn("availability_span",r)

    def test_legal_help_not_automatically_local(self):
        prev = "The hotline is available to connect survivors to free legal aid in qualifying counties who cannot afford an attorney."
        now = "Survivors can call "+ONE+"."
        for lead,tail,status in ((prev+" ","","A"),(prev+"\n","","U"),(prev+" "," "+TWO,"U"),
                                 (prev+" "," Correction!","U"),(TWO+" "+prev+" ","","U"),
                                 (prev+" □. ","","U"),(prev+"\n\n","","U")):
            s = lead+now+tail
            r = item("U",len(lead),len(lead)+len(now)-1,rule="U.contact_purpose",
                     obj=None,verb=pos(s,"call"),route_target=pos(s,ONE))
            with patch.object(c,"_event",return_value=True):
                c._legal(s,now,len(lead),r)
            self.assertEqual(r["kind"],status)
            if status=="A":
                self.assertEqual(r["condition_cues"],[pos(s,"in qualifying counties who cannot afford an attorney")])
                self.assertEqual(r["fee"],"free")
        s = prev+" "+now
        r = item("U",len(prev)+1,len(s)-1,rule="U.contact_purpose",
                 obj=None,verb=pos(s,"call"),route_target=pos(s,ONE))
        c._legal(s,now,len(prev)+1,r)
        self.assertEqual((r["kind"],r["rule"]),("U","U.event"))
        self.assertEqual(r["purpose_span"],pos(s,"free legal aid"))

    def test_organization_channel(self):
        s = "211 LA disseminates □ via phone, text"
        r = item("A",0,s.index(","),rule="A.link",core="K-R12-02",
                 verb=pos(s,"phone"),obj=pos(s,"211"),access="phone|place")
        other = dict(r,verb=pos(s,"text"))
        self.assertTrue(c._role(r,s,0))
        self.assertEqual(r["kind"],"B")
        self.assertEqual(r["method_span"],pos(s,"phone"))
        self.assertFalse(r["access"] or r["entries"] or r["verb"])
        self.assertFalse(c._role(other,s,0))
        self.assertEqual(other["kind"],"A")

    def test_single_and_dual_short_methods(self):
        s = "dial 2-1-1"
        r = item("A",0,len(s),rule="A.link",core="K-R12-02",
                 verb=[0,4],obj=pos(s,"2-1-1"),access="website")
        c._annotate_number(r,s)
        self.assertEqual(r["contact_methods"],[["phone",0,4]])
        self.assertEqual(r["route_target"],pos(s,"2-1-1"))
        self.assertEqual(r["access"],"phone|website")
        s = "Emergency housing via Airbnb and 211 LA: Call 211 or visit 211LA.org/LA-Wildfires"
        x = s.index("Call")
        a = item("U",x,x+8,rule="U.speech_or_channel",core="K-R12-02",verb=[x,x+4],obj=[x+5,x+8])
        b = item("U",s.index("visit"),len(s),rule="R.locate",core="K-R12-02",
                 verb=pos(s,"visit"),obj=pos(s,"211LA.org"),access="website")
        keep = deepcopy([a,b])
        c._housing([a,b],s,0)
        self.assertEqual(a["access"],"phone|website")
        self.assertEqual(a["information"],[pos(s,"211LA.org/LA-Wildfires")])
        self.assertEqual(b["rule"],"X.linked_channel")
        keep[1]["support"]=[[0,1]]
        before=deepcopy(keep)
        c._housing(keep,s,0)
        self.assertEqual(before,keep)

    def test_phone_after_fema(self):
        s = "Call the FEMA Helpline at "+ONE
        r = item("A",0,s.index(" at"),core=None,operation="fema_contact",verb=[0,4],
                 obj=pos(s,"FEMA Helpline"),clause=[0,len(s)])
        for extended in (s+" or "+TWO,s+"0",s+"x"):
            q=dict(r,clause=[0,len(extended)])
            c._direct_route(q,extended)
            self.assertNotIn("route_target",q)
        c._direct_route(r,s)
        self.assertEqual(r["route_target"],pos(s,ONE))
        self.assertEqual(r["access"],"phone")

    def test_supplement_without_global_sentence_change(self):
        s = "□.gov. To speak with a FEMA specialist directly call the FEMA Helpline at "+ONE
        hits = [p for k,p in c.candidates(s) if p["operation"]=="fema_contact"]
        self.assertEqual(len(hits),1)
        self.assertEqual(list(hits[0]["verb"]),pos(s,"call"))
        self.assertEqual(list(hits[0]["route_target"]),pos(s,ONE))


class Interface(unittest.TestCase):
    def test_isolated_hook(self):
        self.assertEqual(DEFAULT,"R11-E.1")
        with patch.object(c,"review_group",wraps=c.review_group) as hook:
            for v in VERSIONS:
                if v != NEW:
                    analyze("□",v)
            hook.assert_not_called()
            analyze("□",NEW)
            hook.assert_called_once()

    def test_compare(self):
        for v in ("R11-E.2",OLD):
            self.assertEqual(compare("□",v,NEW)["by_scope"]["public"]["status"],["No","No"])

    def test_docs(self):
        docs=(Path(__file__).resolve().parents[1]/"docs/contact.md").read_text(encoding="utf-8")
        for k in (NEW,"contact_methods","availability_span","route_target","E.161","211la.org","lafla.org"):
            self.assertIn(k,docs)


if __name__ == "__main__":
    unittest.main()
