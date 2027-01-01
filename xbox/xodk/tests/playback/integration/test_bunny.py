# SPDX-License-Identifier: GPL-2.0-or-later
"""Deliberate faults for the numbered film comparison."""
import unittest

from bunny import score


class Film(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.times = [n/60 for n in range(38074)]
        cls.starts = [(2*n, n) for n in range(19037)]

    def test_complete(self):
        s = score(self.times, self.starts)
        self.assertEqual((s['missing'], s['ideal'], s['source_speed']), (0, 19035, 1))

    def test_misses_with_perfect_holds(self):
        s = score(self.times, [(0, 0), (2, 1), (4, 19035), (6, 19036)])
        self.assertEqual((s['missing'], s['ideal']), (19033, 1))

    def test_slow_but_complete(self):
        s = score([2*t for t in self.times], self.starts)
        self.assertEqual((s['missing'], s['ideal'], s['source_speed']), (0, 0, .5))

    def test_reject_invalid(self):
        for bad in (self.starts[1:], self.starts[:-1], self.starts[:3]+self.starts[2:],
                    [(1, 0), (0, 1), (5, 2), (6, 19036)]):
            with self.assertRaises(ValueError):
                score(self.times, bad)


if __name__ == '__main__':
    unittest.main()
