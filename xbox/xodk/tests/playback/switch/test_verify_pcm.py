# SPDX-License-Identifier: GPL-2.0-or-later
import unittest

from verify_pcm import compare


class Samples(unittest.TestCase):
    def setUp(self):
        self.data = bytes(793800 * 4)
        checksum = (2166136261 * 16777619 ** 2) & 0xffffffff
        self.log = ''.join(
            f'2004-01-01 00:00:00.100 QA seek begin target={target} from=1024\n'
            f'2004-01-01 00:00:00.175 QA seek ready target={target} cursor={target} '
            f'count=1 checksum={checksum}\n'
            for target in (396900, 198450, 714420))

    def test_all_three_windows(self):
        rows = list(compare(self.data, self.log, 1))
        self.assertEqual([row[1] for row in rows], [396900, 198450, 714420])
        self.assertEqual([row[-1] for row in rows], [75] * 3)

    def test_bad_evidence(self):
        for log in ('', self.log * 2, self.log.replace('cursor=396900', 'cursor=396899'),
                    self.log.replace('checksum=', 'checksum=1'), self.log.replace('count=1', 'count=0')):
            with self.assertRaises(ValueError):
                list(compare(self.data, log, 1))

    def test_missing_reference(self):
        with self.assertRaises(ValueError):
            list(compare(self.data[:400000 * 4], self.log, 1))
