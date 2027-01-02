# SPDX-License-Identifier: GPL-2.0-or-later
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from audit import audit, read


class Acceptance(unittest.TestCase):
    def setUp(self):
        self.events = [
            dict(phase='large.' + step, free=4096000, state='playing',
                 window='fullscreenvideo', pos=pos)
            for step, pos in [('before', 0), ('open', 1), ('advance', 2), ('continued', 10)]
        ]
        self.events[0].update(state='idle', window='home')
        self.events.extend(dict(self.events[0], phase=p) for p in ('large.stop', 'settled'))
        self.log = ('Xbox movie open: 4156 KiB available\n'
                    'MP4 wall=5100ms media=5090ms decoded=125 presented=120 samples=245000 underruns=0')

    def test_interrupted_journal_preserves_logged_failure(self):
        with TemporaryDirectory() as tmp:
            case = Path(tmp)
            for data in ('{', '{}', 'null'):
                (case / 'events.jsonl').write_text(data)
                (case / 'kodi.log').write_text(self.log)
                self.assertEqual(read(case, 'l', 1)['status'], 'unverified')
                (case / 'kodi.log').write_text('cannot start decoder')
                result = read(case, 'l', 1)
                self.assertTrue(result['journal_error'])
                self.assertEqual(result['status'], 'failed')

    def test_settling_polls_are_not_extra_cycles(self):
        poll = dict(self.events[-1], window='visualisation')
        rows = self.events[:-1] + [poll, poll] + self.events[-1:]
        self.assertEqual(audit(rows, self.log, 'l', 1)['cycles'], 1)
        self.assertEqual(audit(rows[:-1], self.log, 'l', 1)['cycles'], 0)

    def test_flac_navigation(self):
        steps = [('first', 1, 1), ('seek', 1, 9), ('seek_progress', 1, 10),
                 ('next', 2, 1), ('previous', 1, 1), ('second', 2, 1),
                 ('second_progress', 2, 3), ('near_end', 2, 16)]
        rows = [dict(phase='flac.' + step, free=1024, signal=f'Signal {track}', pos=pos)
                for step, track, pos in steps]
        rows.extend([dict(self.events[-1], phase='flac.eof'), self.events[-1]])
        log = 'Xbox movie open: Xbox flac playback finished at PCM frame 793800' * 4
        self.assertEqual(audit(rows, log, 'f', 1)['status'], 'completed')
        for index, change in [(1, dict(pos=1)), (3, dict(signal='Signal 1')), (7, dict(pos=5))]:
            trial = rows.copy()
            trial[index] = dict(rows[index], **change)
            self.assertEqual(audit(trial, log, 'f', 1)['status'], 'unverified')

    def test_complete(self):
        self.assertEqual(audit(self.events, self.log, 'l', 1)['status'], 'completed')

    def test_decoder_error_survives_missing_samples(self):
        self.assertEqual(audit([], 'cannot start decoder: exception', 'l', 1)['status'], 'failed')

    def test_missing_texture_fails_even_after_return_to_home(self):
        result = audit(self.events, self.log + '\nAllocate - Could not allocate 524288 bytes. Out of memory.',
                       'l', 1)
        self.assertTrue(result['playback_complete'])
        self.assertEqual(result['status'], 'failed')

    def test_audio_error(self):
        self.assertEqual(audit(self.events, self.log + "\nCouldn't create audio thread",
                               'l', 1)['status'], 'failed')

    def test_dashboard_alone_is_inconclusive(self):
        self.assertEqual(audit(self.events[-1:], self.log, 'l', 1)['status'], 'unverified')

    def test_interrupted_or_missing_decoder_log(self):
        for events, log in [(self.events[:-1], self.log), (self.events, ''),
                            (self.events, self.log.replace('presented=120', 'presented=0'))]:
            self.assertEqual(audit(events, log, 'l', 1)['status'], 'unverified')

    def test_missing_second_report(self):
        results = audit(self.events * 2, self.log + '\nXbox movie open: 4000 KiB available', 'l', 2)
        self.assertEqual(results['status'], 'unverified')


if __name__ == '__main__':
    unittest.main()
