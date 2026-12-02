
"""Unit tests for SmartForm bicep curl detection."""

import unittest
from types import SimpleNamespace

from bicep_curls import BicepCurlAnalyzer, joint_angle


def p(x, y):
    return SimpleNamespace(x=x, y=y)


class CurlTests(unittest.TestCase):

    def tracker(self, **opts):
        return BicepCurlAnalyzer(
            smoothing=1.0,
            **opts
        )

    def feed(self, angles, **opts):
        t = self.tracker(**opts)
        results = [
            t.update_angle(angle)
            for angle in angles
        ]
        return t, results

    def test_elbow_90(self):
        self.assertAlmostEqual(
            joint_angle(
                p(0, 1),
                p(0, 0),
                p(1, 0)
            ),
            90
        )

    def test_collinear_angle(self):
        self.assertAlmostEqual(
            joint_angle(
                p(0, -1),
                p(0, 0),
                p(0, 1)
            ),
            180
        )

    def test_zero_vector(self):
        self.assertIsNone(
            joint_angle(
                p(0, 0),
                p(0, 0),
                p(0, 1)
            )
        )

    def test_full_rep_and_phases(self):

        t, rs = self.feed([
            170, 140, 110, 70, 55,
            55, 85, 110, 160
        ])

        self.assertEqual(t.reps, 1)

        phases = [r.phase for r in rs]

        self.assertIn(
            "curling_up",
            phases
        )

        self.assertIn(
            "fully_curled",
            phases
        )

        self.assertIn(
            "lowering_down",
            phases
        )

        self.assertEqual(
            rs[-1].event,
            "full_rep"
        )

    def test_two_reps(self):

        t, _ = self.feed([
            170, 140, 55, 100, 160,
            120, 50, 90, 160
        ])

        self.assertEqual(t.reps, 2)

    def test_partial_rep(self):

        t, rs = self.feed([
            170, 140, 115,
            100, 120, 165
        ])

        self.assertEqual(t.reps, 0)
        self.assertEqual(t.partial_reps, 1)

        self.assertEqual(
            rs[-1].event,
            "partial_rep"
        )

    def test_small_wiggle_is_not_partial(self):

        t, _ = self.feed([
            170, 160, 148,
            155, 170
        ])

        self.assertEqual(
            (t.reps, t.partial_reps),
            (0, 0)
        )

    def test_no_start_mid_curl(self):

        t, _ = self.feed([
            50, 100, 160
        ])

        self.assertEqual(t.reps, 0)

    def test_missing_does_not_increment(self):

        t, _ = self.feed([
            170, 120, 55,
            None, 90, 160
        ])

        self.assertEqual(t.reps, 1)

    def test_long_tracking_loss_resets_cycle(self):

        t = self.tracker(
            max_missing_frames=2
        )

        for angle in [
            170, 120, 50,
            None, None, None, 160
        ]:
            t.update_angle(angle)

        self.assertEqual(t.reps, 0)

    def test_swing_flag(self):

        result = self.tracker().update_angle(
            100,
            swing=True
        )

        self.assertEqual(
            result.form_error,
            "upper_arm_swing"
        )

    def test_swing_requires_three_frames(self):

        t = self.tracker()

        t.update_angle(
            170,
            upper_arm_angle=35
        )

        t.update_angle(
            140,
            upper_arm_angle=35
        )

        r = t.update_angle(
            100,
            upper_arm_angle=35
        )

        self.assertEqual(
            r.event,
            "upper_arm_swing"
        )

    def test_one_swing_event_no_spam(self):

        t = self.tracker()

        events = [
            t.update_angle(
                130,
                upper_arm_angle=40
            ).event
            for _ in range(8)
        ]

        self.assertEqual(
            events.count("upper_arm_swing"),
            1
        )

    def test_angle_smoothing(self):

        t = BicepCurlAnalyzer(
            smoothing=0.5
        )

        t.update_angle(170)

        r = t.update_angle(150)

        self.assertAlmostEqual(
            r.angle,
            160
        )

    def test_invalid_angle_treated_as_missing(self):

        t = self.tracker()

        self.assertIsNone(
            t.update_angle(
                float("nan")
            ).angle
        )

    def test_no_double_count_on_extended_hold(self):

        t, _ = self.feed([
            170, 140, 50, 100,
            160, 160, 160, 160
        ])

        self.assertEqual(t.reps, 1)


if __name__ == "__main__":
    unittest.main()
