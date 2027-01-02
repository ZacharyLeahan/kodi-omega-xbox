# SPDX-License-Identifier: GPL-2.0-or-later
import unittest

from compare import compare


class Comparison(unittest.TestCase):
    def setUp(self):
        self.base = dict(ram=64, limited=True, snapshot='seed', route='vml', expected=1,
                         status='completed', peak_reported_underruns=0, min_sample_kib=1024,
                         settled_kib=[1700])

    def test_signed_deltas(self):
        after = dict(self.base, min_sample_kib=980, settled_kib=[1742])
        self.assertEqual(compare(self.base, after),
                         dict(comparison='completed', min_sample_delta_kib=-44, final_delta_kib=42))

    def test_mismatches(self):
        for diff in (dict(ram=128), dict(limited=False), dict(route='l'), dict(expected=2),
                     dict(snapshot='changed'), dict(status='unverified'),
                     dict(peak_reported_underruns=None)):
            self.assertEqual(compare(self.base, dict(self.base, **diff))['comparison'], 'unverified')

    def test_failure(self):
        for diff in (dict(status='failed'), dict(peak_reported_underruns=1)):
            self.assertEqual(compare(self.base, dict(self.base, **diff))['comparison'], 'regression')

    def test_missing_reference(self):
        self.assertEqual(compare(dict(self.base, status='failed'), self.base)['comparison'],
                         'unverified')
