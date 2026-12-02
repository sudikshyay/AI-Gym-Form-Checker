
"""SmartForm - bilateral bicep curl tracking (macOS and Raspberry Pi OS)."""

import argparse
import csv
import shutil
import subprocess
import sys
import time
from pathlib import Path


# Allow exercise modules to import SmartForm shared utilities
PROJECT_ROOT = Path(__file__).resolve().parent.parent

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from smartform_camera import open_camera
from smartform_audio import SmartFormAudio


import cv2
import mediapipe as mp

from bicep_curls import BicepCurlAnalyzer, joint_angle


ROOT = Path(__file__).resolve().parent.parent
MODEL = ROOT / "pose_landmarker_full.task"
LOG = ROOT / "logs" / "bicep_curl_results.csv"
LOG.parent.mkdir(parents=True, exist_ok=True)

SIDES = {
    "left": (11, 13, 15, 23),
    "right": (12, 14, 16, 24),
}


# ---------------------------------------
# AUDIO FEEDBACK
# ---------------------------------------

class Speaker:
    def __init__(self):
        self.engine = (
            "say" if sys.platform == "darwin"
            else "espeak-ng"
        )

        self.available = shutil.which(self.engine) is not None
        self.last_spoken = -1e9
        self.process = None

        if not self.available:
            print(f"Audio disabled: {self.engine} not installed")

    def speak(self, message):
        if not self.available:
            return

        if time.monotonic() - self.last_spoken < 1.5:
            return

        if (
            self.process is not None
            and self.process.poll() is None
        ):
            return

        try:
            self.process = subprocess.Popen(
                [self.engine, message],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            self.last_spoken = time.monotonic()

        except OSError as error:
            print(f"Audio error: {error}")
            self.available = False

    def close(self):
        if (
            self.process is not None
            and self.process.poll() is None
        ):
            self.process.terminate()


# ---------------------------------------
# TRACK ONE ARM
# ---------------------------------------

def measure_arm(pose, side, frame):
    """Return elbow and upper-arm angles."""

    if not pose:
        return None, None

    shoulder, elbow, wrist, hip = (
        pose[i] for i in SIDES[side]
    )

    if any(
        getattr(p, "visibility", 1.0) < 0.5
        for p in (shoulder, elbow, wrist, hip)
    ):
        return None, None

    height, width = frame.shape[:2]

    coords = [
        (int(p.x * width), int(p.y * height))
        for p in (shoulder, elbow, wrist)
    ]

    color = (
        (0, 220, 100) if side == "left"
        else (255, 170, 50)
    )

    cv2.line(frame, coords[0], coords[1], color, 3)
    cv2.line(frame, coords[1], coords[2], color, 3)

    for pt in coords:
        cv2.circle(frame, pt, 5, color, -1)

    elbow_angle = joint_angle(
        shoulder, elbow, wrist
    )

    upper_arm_angle = joint_angle(
        elbow, shoulder, hip
    )

    return elbow_angle, upper_arm_angle


def draw(frame, text, y, color=(255, 255, 255)):
    cv2.putText(
        frame,
        text,
        (15, y),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.55,
        color,
        2,
        cv2.LINE_AA,
    )


# ---------------------------------------
# MAIN APPLICATION
# ---------------------------------------

def main():

    parser = argparse.ArgumentParser(
        description="SmartForm bilateral curl tracking"
    )

    parser.add_argument(
        "--side",
        choices=("both", "left", "right"),
        default="both",
    )

    parser.add_argument(
        "--camera",
        type=int,
        default=0,
    )

    parser.add_argument(
        "--no-audio",
        action="store_true",
    )

    args = parser.parse_args()

    if not MODEL.is_file() or MODEL.stat().st_size == 0:
        raise FileNotFoundError(
            f"Missing model: {MODEL}"
        )

    # Use a separate analyzer for each arm.
    active_sides = (
        ("left", "right")
        if args.side == "both"
        else (args.side,)
    )

    analyzers = {
        side: BicepCurlAnalyzer()
        for side in active_sides
    }

    speaker = (
        None 
        if args.no_audio 
        else SmartFormAudio(enabled=True)
    )

    backend = (
        cv2.CAP_AVFOUNDATION
        if sys.platform == "darwin"
        else cv2.CAP_V4L2
    )

    camera = open_camera(camera_index=args.camera)

    if not camera.isOpened():
        raise RuntimeError(
            f"Could not open camera index {args.camera}"
        )

    camera.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

    options = mp.tasks.vision.PoseLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(
            model_asset_path=str(MODEL)
        ),
        running_mode=mp.tasks.vision.RunningMode.VIDEO,
        num_poses=1,
    )

    start = time.monotonic()
    previous_frame = None
    fps = 0.0
    last_stamp = -1

    print(f"SmartForm running: {args.side}")
    print("Press ESC to exit.")

    try:
        with (
            mp.tasks.vision.PoseLandmarker.create_from_options(
                options
            ) as detector,
            LOG.open("w", newline="") as output,
        ):

            writer = csv.writer(output)

            writer.writerow([
                "elapsed_ms",
                "side",
                "elbow_angle_deg",
                "upper_arm_angle_deg",
                "phase",
                "reps",
                "partial_reps",
                "form_error",
                "feedback",
                "event",
                "valid_pose",
                "fps",
                "inference_ms",
            ])

            while True:

                success, frame = camera.read()

                if not success:
                    print("Camera frame unavailable")
                    break

                now = time.monotonic()

                # FPS calculation
                if (
                    previous_frame is not None
                    and now > previous_frame
                ):
                    instant_fps = 1.0 / (
                        now - previous_frame
                    )

                    fps = (
                        instant_fps
                        if fps == 0
                        else 0.8 * fps + 0.2 * instant_fps
                    )

                previous_frame = now

                stamp = max(
                    last_stamp + 1,
                    int((now - start) * 1000),
                )

                last_stamp = stamp

                # Convert image for MediaPipe.
                rgb = cv2.cvtColor(
                    frame,
                    cv2.COLOR_BGR2RGB,
                )

                image = mp.Image(
                    image_format=mp.ImageFormat.SRGB,
                    data=rgb,
                )

                inference_start = time.monotonic()

                detection = detector.detect_for_video(
                    image,
                    stamp,
                )

                inference_ms = (
                    time.monotonic() - inference_start
                ) * 1000

                pose = (
                    detection.pose_landmarks[0]
                    if detection.pose_landmarks
                    else None
                )

                draw(
                    frame,
                    "SmartForm | BICEP CURLS",
                    30,
                    (0, 255, 180),
                )

                # --------------------------------
                # ANALYZE LEFT AND RIGHT ARMS
                # --------------------------------

                for index, side in enumerate(active_sides):

                    angle, upper_arm_angle = measure_arm(
                        pose,
                        side,
                        frame,
                    )

                    result = analyzers[side].update_angle(
                        angle,
                        upper_arm_angle=upper_arm_angle,
                    )

                    y = 75 + index * 145

                    draw(
                        frame,
                        f"{side.upper()} "
                        f"Reps: {result.reps} "
                        f"Partial: {result.partial_reps}",
                        y,
                    )

                    draw(
                        frame,
                        "Phase: " + result.phase.replace(
                            "_", " "
                        ),
                        y + 29,
                    )

                    angle_text = (
                        f"{result.angle:.1f}"
                        if result.angle is not None
                        else "--"
                    )

                    draw(
                        frame,
                        f"Elbow: {angle_text} deg",
                        y + 58,
                    )

                    feedback_color = (
                        (0, 170, 255)
                        if result.form_error
                        else (255, 255, 255)
                    )

                    draw(
                        frame,
                        "Feedback: " + result.feedback,
                        y + 87,
                        feedback_color,
                    )

                    # -----------------------------
                    # VOICE FEEDBACK
                    # -----------------------------

                    if speaker and result.event:

                        messages = {
                            "full_rep": (
                                f"{side} rep "
                                f"{result.reps} completed"
                            ),
                            "partial_rep": (
                                f"{side} arm: "
                                "complete the curl"
                            ),
                            "upper_arm_swing": (
                                f"{side} arm: "
                                "keep upper arm steady"
                            ),
                        }

                        if result.event in messages:
                            speaker.speak(
                                messages[result.event]
                            )

                    # -----------------------------
                    # CSV LOGGING
                    # -----------------------------

                    writer.writerow([
                        stamp,
                        side,
                        (
                            round(result.angle, 2)
                            if result.angle is not None
                            else ""
                        ),
                        (
                            round(upper_arm_angle, 2)
                            if upper_arm_angle is not None
                            else ""
                        ),
                        result.phase,
                        result.reps,
                        result.partial_reps,
                        result.form_error or "",
                        result.feedback,
                        result.event or "",
                        result.angle is not None,
                        round(fps, 2),
                        round(inference_ms, 2),
                    ])

                # --------------------------------
                # PERFORMANCE DISPLAY
                # --------------------------------

                draw(
                    frame,
                    f"FPS: {fps:.1f} | "
                    f"Inference: {inference_ms:.1f} ms",
                    frame.shape[0] - 15,
                )

                cv2.imshow(
                    "SmartForm - Bicep Curl Checker",
                    frame,
                )

                if cv2.waitKey(1) & 0xFF == 27:
                    break

    finally:

        camera.release()
        cv2.destroyAllWindows()

        if speaker:
            speaker.close()

        print(f"CSV saved to: {LOG}")


if __name__ == "__main__":
    main()
