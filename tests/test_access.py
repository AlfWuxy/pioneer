"""服务关系。用字段、坐标、局部词形和符号占位做回归，不生成或保存新闻样本。"""
from copy import deepcopy
from pathlib import Path
import unittest
from unittest.mock import patch

from actiondict import DEFAULT, SCOPED_VERSIONS, access, analyze, compare, measures, schedules as sch
from tests.test_guidance import item

NEW, OLD = "R11-E.3.7", "R11-E.3.6"


def entry(s, term, mode, start=0):
    a = s.index(term, start)
    return [mode, a, a+len(term)]


def service(s, *entries, **fields):
    attrs = dict(clause=[0, len(s)], obj=None, verb=None, core="OTHER", entries=list(entries),
                 access="|".join(sorted({v[0] for v in entries})))
    return item("S", 0, len(s), **dict(attrs, **fields))


def pending(s, *dates, **fields):
    attrs = dict(clause=[0, len(s)], obj=[0, 1], core="K-R06-01", prior_rule="3d",
                 rule="S.deadline", risks=["multiple_deadlines"], review_fields=["date"],
                 date_pending=list(dates))
    attrs.update(fields)
    return item("U", *attrs["obj"], **attrs)


class TimedServices(unittest.TestCase):
    @staticmethod
    def pair(a="until January 1, 2026", b="until July 1, 2027", g1="tenants", g2="homeowners"):
        # 重复月份或日期也必须按实际位置核对。
        s = f"{a} for {g1} and {b} for {g2}"
        m = sch._PAIRS.fullmatch("FEMA Individual Assistance for 2025 fire survivors has been extended " + s)
        s = m.string
        d1 = entry(s, a, "deadline")
        return s, m, [d1, entry(s, b, "deadline", d1[-1])]

    def test_distinct_groups_bound_to_original_dates(self):
        s, m, dates = self.pair()
        for values in (dates, dates[::-1]):
            pairs = sch.pair_limits(m, values, 0)
            self.assertEqual([r["entry"] for r in pairs], dates)
            self.assertEqual([s[slice(*r["beneficiary"])] for r in pairs], ["tenants", "homeowners"])
        self.assertFalse(sch.pair_limits(m, dates, 1))

    def test_guard_disagreement_or_spurious_entry(self):
        _, m, dates = self.pair()
        for malformed in ([], dates[:1], dates + dates[:1], [dates[0]]*2, [["time", *v[1:]] for v in dates]):
            self.assertFalse(sch.pair_limits(m, malformed, 0))
        for wrong in ("through April 31, 2026", "until February 29, 2025", "through Monday, January 1, 2026",
                      "until Aprİl 1, 2026", "until July 1, 2024", "until July 1, 2026 and August 1"):
            _, m, dates = self.pair(a=wrong)
            self.assertFalse(sch.pair_limits(m, dates, 0))

    def test_same_household_category(self):
        for g1, g2 in (("home owners", "homeowners"), ("renters", "tenants"), ("renters", "renters")):
            _, m, dates = self.pair(g1=g1, g2=g2)
            self.assertFalse(sch.pair_limits(m, dates, 0))

    def test_two_limits_one_nomination(self):
        s, _, dates = self.pair()
        r = pending(s, *dates)
        with patch.object(sch.base, "LOCAL", r"."):
            sch.resolve(s, r, r["clause"])
        self.assertTrue(measures.deadline_only(r))
        self.assertEqual(r["operation"], "assistance_extension")
        self.assertEqual(measures.decision([r], "resident"), "Yes")
        self.assertEqual(measures.decision([r], "resident_without_deadline_only"), "No")
        self.assertNotIn("date_pending", r)
        self.assertIsNone(r["step"])
        self.assertIsNone(r["core"])

    def test_no_relaxation_of_independent_concerns(self):
        s, _, dates = self.pair()
        for fields in (dict(direction="avoid"), dict(prior_rule="3a"), dict(review_fields=["date", "audience"]),
                       dict(operation="unit"), dict(possible=["A", "S"]), dict(support=[[0, 2]]),
                       dict(risks=["multiple_deadlines", "state_past"]), dict(obj=[27, 31]), dict(condition_cues=[[0, 1]]),
                       dict(entries=[["place", 0, 2]]), dict(alternatives=[["S", "unit"]])):
            r = pending(s, *dates, **fields)
            before = deepcopy(r)
            with patch.object(sch.base, "LOCAL", r"."):
                sch.resolve(s, r, r["clause"])
            self.assertEqual(r, before)

    def test_full_unit_and_event(self):
        s, _, dates = self.pair()
        for raw, flags in ((s+" but □", (True, True, False)), (s, (False, True, False)),
                           (s, (True, False, False)), (s, (True, True, True)),
                           (s.replace("2025", "2024"), (True, True, False))):
            r = pending(s, *dates)
            with patch.object(sch.base, "has", side_effect=flags):
                sch.resolve(raw, r, [0, len(raw)])
            self.assertEqual(r["kind"], "U")

    def test_weekend_without_converting_to_calendar_dates(self):
        s = "X is offering free food for fire victims this weekend"
        a = s.index("food")
        r = pending(s, rule="S.time_link", core="K-R06-06", risks=[], review_fields=[], obj=[a, a+4])
        with patch.object(sch.base, "LOCAL", r"."):
            sch.resolve(s, r, r["clause"])
        self.assertEqual(r["entries"], [entry(s, "this weekend", "time")])
        self.assertEqual(r["kind"], "S")
        self.assertFalse(sch._SUPPLIES.fullmatch(s.replace("this", "last")))
        self.assertFalse(sch._SUPPLIES.fullmatch(s.replace("this", "every")))

    def test_laundry_schedule(self):
        for amount, part, hours, expected in (
                ("six", "evening", "5:30PM – 8:30PM", "S"), ("4", "", "11am-2pm", "S"),
                ("2", "morning", "9am - 9am", "U"), ("0", "", "1pm-2pm", "U"),
                ("zero", "", "1pm-2pm", "U"), ("no", "", "1pm-2pm", "U"),
                ("4", "morning", "5pm - 6pm", "U"), ("2", "evening", "6am-9am", "U"),
                ("2", "", "13pm-2pm", "U"), ("2", "", "1:66pm-2pm", "U"),
                ("2", "", "10pm-3am", "U")):
            s = ("X Laundry will help those who lost their homes in the Eaton Fire do " + amount +
                 " loads of laundry for free, every Wednesday " + (part+" " if part else "") + "from " + hours)
            r = pending(s, rule="S.entry", core="K-R06-08", risks=["missing_entry", "time_link"],
                        review_fields=["service_link"], obj=[2, 9])
            sch.resolve(s, r, r["clause"])
            self.assertEqual(r["kind"], expected)
            if expected == "S":
                self.assertTrue(s[slice(*r["obj"])].endswith("loads of laundry"))
                self.assertEqual(s[slice(*r["entries"][0][1:])], s[s.index("every"):])
                self.assertEqual(r["fee"], "free")
                self.assertIsNone(r["core"])

class ResponseAndLocation(unittest.TestCase):
    first = "X Counseling Center is offering: therapy sessions, free assessment within 48 hours."
    tail = " X answers calls live. If your call goes to voicemail, they respond within 24 hours. "
    phone = "000-000-0000 x22"

    def test_readers_deadlines_survive(self):
        for term in ("request a free assessment", "book an initial evaluation", "pick up your order",
                     "submit your initial evaluation", "return the form", "complete payment", "apply"):
            self.assertFalse(list(sch.response_times(term+" within 48 hours", 0)))

    def test_speaker_time_requires_alignment(self):
        s = self.first
        r = service(s, entry(s, "48 hours", "time"))
        before = deepcopy(r)
        access._entry(s, r)
        self.assertEqual(r, before)
        s += " The office will respond within 24 hours."
        r = service(s, entry(s, "within 48 hours", "time"))
        access._entry(s, r)
        self.assertEqual(r["kind"], "U")
        self.assertEqual(r["turnaround"], [entry(s, "within 48 hours", "assessment")])
        self.assertFalse(r["entries"])

    def test_complete_support_and_provider(self):
        s = self.first + self.tail + self.phone
        e = entry(s, "within 48 hours", "time")
        r = service(self.first, e, core="K-R10-01", obj=[2, 12])
        access._entry(s, r)
        self.assertEqual(r["entries"], [entry(s, self.phone, "phone")])
        self.assertEqual(r["kind"], "S")
        self.assertEqual(r["turnaround"], [entry(s, "within 48 hours", "assessment"),
                                            entry(s, "within 24 hours", "reply")])
        self.assertTrue(s[slice(*r["support"][0])].endswith(self.phone))

    def test_contact_without_binding(self):
        for pre, after in (("Y ", self.tail), ("", self.tail.replace(" X ", " Y ")), ("", " □. "+self.tail),
                           ("", "\n"+self.tail), ("", self.tail.replace(". ", ".\n")),
                           ("", self.tail+"\n"), ("", self.tail+"211 ")):
            body = pre + self.first
            obj = [len(pre)+2, len(pre)+12]
            self.assertIsNone(sch.local_phone(body, body+after+self.phone, len(body), obj))
        for terminal in ("", "211", "311 x22", "911", "988", self.phone+" □", self.phone+" "+self.phone):
            s = self.first + self.tail + terminal
            self.assertIsNone(sch.local_phone(self.first, s, len(self.first), [2, 12]))
        s = self.first + self.tail + self.phone
        self.assertIsNone(sch.local_phone(self.first, s, len(self.first), [0, 1]))

    def test_mixed_support(self):
        s = "□ ◇ The office will respond within 48 hours"
        r = service(s, ["phone", 0, 1], entry(s, "within 48 hours", "time"),
                    support=[[4, len(s)]], clause=[0, 3])
        access._entry(s, r)
        self.assertEqual((r["kind"], r["access"]), ("S", "phone"))
        self.assertEqual(r["turnaround"], [entry(s, "within 48 hours", "reply")])

    def test_partner_address_and_modifier(self):
        for part, after in (("to provide support and shelter", ""), ("in X post", "-Eaton Fire"),
                            ("in X post", "-fire"), ("to provide care", "")):
            s = "□\n" + part + after
            r = service(s, entry(s, part, "place"), clause=[0, 1], support=[[2, len(s)]])
            access._entry(s, r)
            self.assertEqual((r["kind"], r["possible"], r["entries"]), ("U", ["S"], []))
        s = "at X School"
        r = service(s, ["place", 0, len(s)])
        self.assertFalse(access._wrong_place(s, r["entries"][0], r["clause"]))

    def test_affiliation_and_operating_hours(self):
        s = "□ families in X School District"
        r = service(s, ["time", 0, 1], entry(s, "in X School", "place"))
        access._entry(s, r)
        self.assertEqual(r["entries"], [["time", 0, 1]])
        self.assertEqual(r["kind"], "S")
        self.assertEqual(r["rejected_places"], [entry(s, "in X School", "place")[1:]])

    def test_date_risk_still_needs_independent_place(self):
        s = "□ ◇ to provide shelter"
        for mode, verdict in (("phone", "U"), ("place", "S")):
            r = service(s, [mode, 0, 1], entry(s, "to provide shelter", "place"), risks=["date_owner"],
                        date_pending=[["deadline", 2, 3]], review_fields=["date"])
            access._entry(s, r)
            self.assertEqual((r["kind"], r["access"]), (verdict, mode))
            self.assertEqual(r["date_pending"], [["deadline", 2, 3]])
        r = service(s, ["place", 0, 1], entry(s, "to provide shelter", "place"), risks=["expiry_possible"])
        access._entry(s, r)
        self.assertEqual(r["kind"], "U")

    def test_eligibility_is_separate(self):
        s = "□ Tenant is defined as ◇ agreement effective on or before January 7"
        deadline = entry(s, "before January 7", "deadline")
        for extra, verdict in (([], "X"), ([["place", 0, 1]], "S")):
            r = service(s, deadline, *extra)
            access._entry(s, r)
            self.assertEqual(r["kind"], verdict)
            self.assertEqual(r["entries"], extra)
            self.assertEqual(r["eligibility_dates"], [[s.index("agreement"), len(s)]])


class SeparateServices(unittest.TestCase):
    permit = "□ who did not opt in to debris removal program need a debris removal permit by June 1"
    space = "X is offering workspace at X for nonprofits displaced by fires."

    def test_permit_only(self):
        s = self.permit
        unit = entry(s, "debris removal", "obj")[1:]
        r = service(s, entry(s, "by June 1", "deadline"), core="K-R04-01", obj=unit)
        r.update(start=unit[0], end=unit[1])
        access._entry(s, r)
        self.assertEqual((r["kind"], r["possible"], r["entries"]), ("U", ["A"], []))
        self.assertEqual(r["condition_cues"], [entry(s, "by June 1", "deadline")[1:]])
        self.assertIsNone(r["core"])

    def test_alternative_access_is_kept(self):
        for s, target, mode, term, core in ((self.permit, "debris removal", "deadline", "by June 1", "K-R04-01"),
                                            (self.space, "workspace", "place", "at X", "K-R12-01")):
            a, b = entry(s, target, "x")[1:]
            for extra in (dict(support=[[0, 1]]), dict(operation="unit"), dict(start=0, end=1),
                          dict(obj=[0, 1]), dict(entries=[["phone", 0, 1]]),
                          dict(entries=[entry(s, term, mode), ["phone", 0, 1]]),
                          dict(entries=[[mode, 0, 1]]), dict(review_fields=["date"]),
                          dict(date_pending=[["time", 0, 1]])):
                r = service(s, entry(s, term, mode), core=core)
                r.update(start=a, end=b, obj=[a, b])
                r.update(extra)
                old = deepcopy(r)
                access._entry(s, r)
                self.assertEqual(r, old)

    def test_exclusive_organization_access(self):
        s = self.space
        r = service(s, entry(s, "at X", "place"))
        r["end"] -= 1
        access._entry(s, r)
        self.assertEqual((r["rule"], r["entries"]), ("X.organization_only", []))

    def test_service_rename_requires_anchor(self):
        for term, op in (("free showers", "shower"), ("disaster relief navigator", "navigation")):
            s = "□ "+term
            for a in (0, 2):
                r = service(s, ["website", 0, 1], core="K-R06-08")
                r.update(start=a, end=a+1)
                access._entry(s, r)
                self.assertEqual(r["core"], "K-R06-08" if a == 0 else None)
                self.assertEqual(r.get("operation"), None if a == 0 else op)

    def test_heading_only_if_all_times_covered(self):
        s = "Pet Food Pantry: □ ◇ ◇"
        for extra in (dict(), dict(support=[[1, 2]]), dict(date_pending=[["time", 0, 1]]),
                      dict(entries=[["time", 17, 18], ["place", 0, 1]]), dict(entries=[["time", 2, 3]]),
                      dict(risks=["date_owner"]), dict(review_fields=["scope"])):
            a = service(s, ["time", 19, 20], core="K-R14-02", rule="S.entry")
            a.update(start=0, end=3)
            a.update(extra)
            b = service(s, ["time", 19, 22], operation="pet_pickup", rule="S.pet_pickup")
            b.update(start=17, end=18)
            before = deepcopy(b)
            access._pet(s, 0, [a, b])
            self.assertEqual(a["kind"], "S" if extra else "X")
            self.assertEqual(before, b)

    def test_version_interface(self):
        self.assertIn(NEW, SCOPED_VERSIONS)
        self.assertEqual(DEFAULT, "R11-E.1")
        previous = analyze("□", OLD)
        self.assertEqual(dict(previous, version=NEW), analyze("□", NEW))
        self.assertEqual(previous, analyze("□", OLD))
        for older in (OLD, "R11-E.2"):
            self.assertEqual(compare("□", older, NEW)["by_scope"]["service"]["status"], ["No", "No"])

    def test_sources(self):
        doc = (Path(__file__).resolve().parents[1] / "docs/access.md").read_text(encoding="utf-8")
        for key in (NEW, "beneficiary_limits", "turnaround", "eligibility_dates", "rejected_places",
                    "nlsla.org", "jewishla.org", "opportunity.lacounty.gov", "download.edison.com"):
            self.assertIn(key, doc)


if __name__ == "__main__":
    unittest.main()
