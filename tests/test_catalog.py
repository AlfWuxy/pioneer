"""本地字段与来源完整性检查，不读取研究数据。"""
from collections import Counter
import unittest

from tools.build_catalog import build


class CatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = build(check=True)

    def test_inventory(self):
        rows = self.data["rules"]
        self.assertEqual(Counter(r["kind"] for r in rows), {"模板": 1310, "动宾框": 170, "补充": 16})
        self.assertEqual(len({r["rule"] for r in rows}), 1496)
        self.assertEqual(len(self.data["cores"]), 91)
        self.assertEqual(sum(c["topic"].startswith("PUB") for c in self.data["cores"].values()), 3)

    def test_review_priority(self):
        selected = [r for r in self.data["rules"] if r["priority"]]
        self.assertEqual(Counter(r["priority"] for r in selected), {"跨句": 52, "改类": 3})
        self.assertEqual(len({r["core"] for r in selected}), 32)
        self.assertEqual({r["rule"] for r in selected if r["priority"] == "改类"}, {"F048", "F051", "F119"})

    def test_source_levels(self):
        self.assertEqual(len({r["url"] for r in self.data["sources"]}), 109)
        self.assertEqual(Counter(r["support"] for r in self.data["sources"]), {"direct": 141, "partial": 12})
        extra = {r["rule"]: r["source_keys"].split() for r in self.data["rules"] if r["source_keys"]}
        self.assertEqual((len(self.data["extra"]), len(extra), sum(map(len, extra.values()))), (11, 22, 25))
        self.assertEqual(extra["K-R05-05/p5"], ["S02", "S09", "S10"])
        self.assertEqual(extra["K-R05-05/p9"], ["S05"])
        self.assertEqual(extra["K-R08-04/p4"], ["S06"])
