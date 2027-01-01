# SPDX-License-Identifier: GPL-2.0-or-later
"""Deterministic, media-free checks for the unnumbered film matcher."""
import unittest
from audit import cadence, identify, bracket, lag, N, FS, clockmatch, mute_screen
import numpy as np


class Evidence(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(733)
        video = rng.normal(size=(48, 1120)).astype("f")
        video -= video.mean(axis=1, keepdims=True)
        video /= np.linalg.norm(video, axis=1)[:, None]
        self.ref = video
        self.t = np.arange(120) / 60
        self.rt = np.arange(48) / 24
        self.ids = np.repeat(np.arange(48), [3, 2]*24)
        self.clock = np.array([np.arange(-.5, 2.6, .5), np.zeros(7)])

    def test_motion_and_ambiguity(self):
        ids, src, valid = identify(self.rt, self.ref, self.t, self.ref[self.ids], self.clock)
        np.testing.assert_array_equal(ids, self.ids)
        self.assertTrue(valid.all())
        _, result = cadence(self.t, ids, src)
        self.assertEqual((result["interior_holds"], result["alternating"]), (46, 45))
        self.ref[9] = self.ref[10]
        self.ref[20] = 0
        ids, src, valid = identify(self.rt, self.ref, self.t, self.ref[self.ids], self.clock)
        self.assertTrue((ids[np.isin(self.ids, [9,10,20])] == -1).all())
        rows, _ = cadence(self.t, ids, src)
        self.assertFalse({8,9,10,11,19,20,21} & {r["source_index"] for r in rows})

    def test_long_hold_jump_and_receiver_gap(self):
        k = np.flatnonzero(self.ids == 20)[0]
        held = np.insert(self.ids, k, [20,20])
        t = np.arange(len(held))/60
        _, bad = cadence(t, held, t)
        self.assertEqual((bad["other"], bad["max_ticks"]), (1,5))
        t[k+1:] += 1/60
        _, gap = cadence(t, held, t)
        self.assertEqual(gap["other"], 0)
        skipped = self.ids[self.ids != 20]
        t = np.arange(len(skipped))/60
        _, jump = cadence(t, skipped, t)
        self.assertEqual(jump["forward_jumps"], 1)

    def test_clock_and_sound(self):
        rng = np.random.default_rng(733)
        sound = rng.normal(0, .1, 10*FS).astype("f")
        self.assertIsNone(lag(np.zeros(N), sound))
        self.assertIsNone(lag(sound[FS:FS+N], np.tile(sound, 2)))
        rt, ct = np.arange(len(sound))/FS, np.arange(8*FS)/FS
        pcm = sound[FS:-FS].copy()
        _, clock = clockmatch(sound, rt, pcm, ct, 0)
        np.testing.assert_allclose(clock[1], 1.)
        normal = mute_screen(sound, rt, pcm, ct, clock)
        self.assertEqual(normal["deep_windows"], 0)
        pcm[3*FS:3*FS+171] = 0.
        self.assertEqual(mute_screen(sound, rt, pcm, ct, clock)["deep_groups"], 1)
        clock[1, 6:] -= .064
        _, ok = bracket(clock, np.array([clock[0,5]+.1]))
        self.assertFalse(ok[0])


if __name__ == "__main__":
    unittest.main()
