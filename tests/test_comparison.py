"""用符号、位置和状态检验两个指标的独立性。"""
from itertools import combinations_with_replacement
import unittest

from actiondict import VERSIONS, analyze, compare_outputs
from actiondict.comparison import overlap_pairs


def exact(a, b):
    if not a or not b:
        return 0
    i, j = a[0]
    return max([exact(a[1:], b)] + [1 + exact(a[1:], b[:k] + b[k+1:]) for k, (x, y) in enumerate(b)
                                 if i < y and x < j])


def output(kind, start):
    return dict(version="v", status={"A": "Yes", "S": "Yes", "U": "Check", "X": "No"}[kind],
                n_steps=None, trail=[dict(kind=kind, start=start, end=start+2)])


class CompareTests(unittest.TestCase):
    def test_against_exhaustive_pairing(self):
        intervals = [(i, j) for i in range(3) for j in range(i + 1, 4)]
        options = [x for n in range(4) for x in combinations_with_replacement(intervals, n)]
        for a in options:
            for b in options:
                pairs = overlap_pairs(a, b)
                self.assertEqual(len(pairs), exact(a, b))
                self.assertEqual(len(pairs), len({i for i, _ in pairs}))
                self.assertEqual(len(pairs), len({j for _, j in pairs}))

    def test_touching_is_disjoint(self):
        result = compare_outputs(output("A", 0), output("S", 2))
        self.assertEqual(result["evidence"]["overlap"], "disjoint")
        self.assertFalse(result["article"]["nomination_changed"])

    def test_uncertain_is_not_no(self):
        result = compare_outputs(output("U", 0), output("X", 0))
        self.assertTrue(result["article"]["status_changed"])
        self.assertFalse(result["article"]["nomination_changed"])
        self.assertEqual(result["evidence"]["overlap"], "no_joint_nomination")

    def test_bad_inputs(self):
        for v in VERSIONS:
            with self.assertRaises(ValueError):
                analyze("   ", v)
        for invalid in [(0, 0), (-1, 2), (True, 3)]:
            with self.assertRaises(ValueError):
                overlap_pairs([invalid], [])
