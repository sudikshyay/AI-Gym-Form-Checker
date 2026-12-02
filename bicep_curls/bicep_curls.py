
"""SmartForm - Bicep Curl Detection and Analysis."""

import math
from dataclasses import dataclass
from typing import Optional


def joint_angle(a, b, c):
    """Calculate the 2D angle ABC in degrees."""

    v1 = (a.x - b.x, a.y - b.y)
    v2 = (c.x - b.x, c.y - b.y)

    n1 = math.hypot(*v1)
    n2 = math.hypot(*v2)

    if n1 < 1e-9 or n2 < 1e-9:
        return None

    cosine = (
        (v1[0] * v2[0] + v1[1] * v2[1])
        / (n1 * n2)
    )

    cosine = max(-1.0, min(1.0, cosine))

    return math.degrees(math.acos(cosine))


@dataclass
class CurlResult:
    reps: int
    phase: str
    angle: Optional[float]
    form_error: Optional[str]
    partial_reps: int = 0
    feedback: str = ""
    event: Optional[str] = None
    upper_arm_angle: Optional[float] = None


class BicepCurlAnalyzer:
    """
    Tracks complete curls, partial curls,
    and excessive upper-arm movement.

    Thresholds are preliminary and require
    testing with real exercise movements.
    """

    def __init__(
        self,
        extended_angle=150,
        curled_angle=65,
        partial_angle=125,
        smoothing=0.6,
        swing_angle=30,
        swing_frames=3,
        max_missing_frames=12
    ):

        self.extended_angle = extended_angle
        self.curled_angle = curled_angle
        self.partial_angle = partial_angle

        self.smoothing = smoothing
        self.swing_angle = swing_angle
        self.swing_frames = swing_frames
        self.max_missing_frames = max_missing_frames

        self.reps = 0
        self.partial_reps = 0

        self.phase = "waiting"

        self.smoothed = None
        self.previous_angle = None

        self.started = False
        self.reached_top = False

        self.minimum_angle = 180.0

        self.missing_frames = 0

        self.swing_streak = 0
        self.swing_reported = False
        self.rep_swing = False

        self.last_feedback = "Position your arm in camera"

    def _reset_cycle(self):
        """Reset the current repetition."""

        self.started = False
        self.reached_top = False

        self.minimum_angle = 180.0

        self.rep_swing = False
        self.swing_reported = False

    def update_angle(
        self,
        angle,
        swing=False,
        upper_arm_angle=None
    ):
        """Update the exercise state using elbow angle."""

        # -----------------------------------------
        # HANDLE MISSING OR INVALID LANDMARKS
        # -----------------------------------------

        if (
            angle is None
            or not math.isfinite(angle)
            or not 0 <= angle <= 180
        ):

            self.missing_frames += 1

            if self.missing_frames > self.max_missing_frames:

                self._reset_cycle()

                self.phase = "waiting"
                self.smoothed = None
                self.previous_angle = None
                self.swing_streak = 0

            return CurlResult(
                self.reps,
                self.phase,
                None,
                None,
                self.partial_reps,
                "Position your arm in camera",
                upper_arm_angle=upper_arm_angle
            )

        self.missing_frames = 0

        # -----------------------------------------
        # SMOOTH ELBOW ANGLE
        # -----------------------------------------

        if self.smoothed is None:
            self.smoothed = angle
        else:
            self.smoothed = (
                self.smoothing * angle
                + (1 - self.smoothing) * self.smoothed
            )

        current = self.smoothed
        previous = self.previous_angle

        delta = (
            0
            if previous is None
            else current - previous
        )

        self.previous_angle = current

        event = None
        form_error = None
        feedback = "Tracking curl"

        # -----------------------------------------
        # UPPER-ARM MOVEMENT DETECTION
        # -----------------------------------------

        bad_arm = (
            swing
            or (
                upper_arm_angle is not None
                and math.isfinite(upper_arm_angle)
                and upper_arm_angle >= self.swing_angle
            )
        )

        if bad_arm:
            self.swing_streak += 1
        else:
            self.swing_streak = 0

        if self.swing_streak >= self.swing_frames or swing:

            form_error = "upper_arm_swing"

            feedback = "Keep your upper arm steady"

            self.rep_swing = True

            if not self.swing_reported:
                event = "upper_arm_swing"
                self.swing_reported = True

        elif not bad_arm:
            self.swing_reported = False

        # -----------------------------------------
        # PHASE 1: WAITING
        # -----------------------------------------

        if self.phase == "waiting":

            if current >= self.extended_angle:
                self.phase = "extended"

        # -----------------------------------------
        # PHASE 2: EXTENDED
        # -----------------------------------------

        elif self.phase == "extended":

            if current < self.extended_angle - 5:

                self.started = True

                self.minimum_angle = min(
                    self.minimum_angle,
                    current
                )

                self.phase = "curling_up"

        # -----------------------------------------
        # PHASE 3: CURLING UP
        # -----------------------------------------

        elif self.phase == "curling_up":

            self.minimum_angle = min(
                self.minimum_angle,
                current
            )

            if current <= self.curled_angle:

                self.reached_top = True
                self.phase = "fully_curled"

            elif (
                delta >= 2
                and current > self.minimum_angle + 8
            ):

                self.phase = "lowering_down"

        # -----------------------------------------
        # PHASE 4: FULLY CURLED
        # -----------------------------------------

        elif self.phase == "fully_curled":

            if (
                delta >= 2
                and current > self.curled_angle + 8
            ):

                self.phase = "lowering_down"

        # -----------------------------------------
        # PHASE 5: LOWERING DOWN
        # -----------------------------------------

        elif self.phase == "lowering_down":

            self.minimum_angle = min(
                self.minimum_angle,
                current
            )

            if current <= self.curled_angle:

                self.reached_top = True
                self.phase = "fully_curled"

            elif current >= self.extended_angle:

                # Complete repetition
                if self.reached_top:

                    self.reps += 1

                    if event is None:
                        event = "full_rep"

                    if form_error is None:
                        feedback = (
                            f"Rep {self.reps} completed"
                        )

                # Incomplete repetition
                elif self.minimum_angle <= self.partial_angle:

                    self.partial_reps += 1

                    if event is None:
                        event = "partial_rep"

                    if form_error is None:
                        feedback = "Complete the full curl"

                self._reset_cycle()

                self.phase = "extended"

            elif (
                delta <= -2
                and current < self.extended_angle - 8
            ):

                self.phase = "curling_up"

        self.last_feedback = feedback

        return CurlResult(
            self.reps,
            self.phase,
            current,
            form_error,
            self.partial_reps,
            feedback,
            event,
            upper_arm_angle
        )
