"""仅用坐标和规则结构验证复读的两阶段分配。"""
import unittest
from actiondict.context import split_windows, review


class WindowsTests(unittest.TestCase):
    def test_net_locations_only(self):
        hits = [dict(start=a, end=b, gap=g) for a, b, g in
                [(0, 6, 0), (1, 10, 7), (1, 10, 6), (2, 11, 9), (2, 11, 8), (3, 15, 10)]]
        out = split_windows(hits)
        self.assertEqual([r["start"] for r in out["through_6"]], [0, 1])
        self.assertEqual([r["start"] for r in out["only_7_to_9"]], [2])
        self.assertEqual(len(out["through_6"][1]["links"]), 1)
        self.assertEqual(len(out["only_7_to_9"][0]["links"]), 2)
        with self.assertRaises(ValueError):
            split_windows([dict(start=0, end=1, gap=-2)])

    def test_review_cannot_nominate(self):
        for stage in ("through_6", "only_7_to_9", "extras"):
            self.assertEqual(review("◆", stage), {"stage": stage, "prompts": []})
        with self.assertRaises(ValueError):
            review("◆", "auto")
