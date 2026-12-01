
"""
smartForm - Smart Workout Form & Feedback
Bicep Curl Detection Module

Features:
- Real-time MediaPipe pose tracking
- Elbow angle calculation
- Automatic repetition counting
- Visual exercise feedback
- Voice announcements (Mac and Raspberry Pi)
- CSV logging

Press ESC to exit.
"""

import csv
import sys
import time
import subprocess
from pathlib import Path

import cv2
import mediapipe as mp

from bicep_curls import BicepCurlAnalyzer, joint_angle


# --------------------------------------------------
# 1. FILE PATHS
# --------------------------------------------------

MODEL = (
    Path(__file__).resolve().parent.parent
    / "pose_landmarker_full.task"
)

LOG = (
    Path(__file__).resolve().parent
    / "bicep_curl_results.csv"
)

if not MODEL.exists() or MODEL.stat().st_size == 0:
    raise FileNotFoundError(
        f"MediaPipe model missing or empty: {MODEL}"
    )


# --------------------------------------------------
# 2. VOICE FEEDBACK SYSTEM
# --------------------------------------------------

last_spoken_time = float("-inf")
last_rep_count = 0
voice_process = None

VOICE_COOLDOWN = 1.5


def speak(message):
    """Provide voice feedback on macOS or Raspberry Pi."""

    global last_spoken_time, voice_process

    current_time = time.monotonic()

    if current_time - last_spoken_time < VOICE_COOLDOWN:
        return

    # Prevent overlapping announcements
    if (
        voice_process is not None
        and voice_process.poll() is None
    ):
        return

    if sys.platform == "darwin":
        command = ["say", message]
    else:
        command = ["espeak-ng", message]

    try:
        voice_process = subprocess.Popen(
            command,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
        last_spoken_time = current_time
    except FileNotFoundError:
        print(f"Audio unavailable: {command[0]} not installed")


# --------------------------------------------------
# 3. MEDIAPIPE SETUP
# --------------------------------------------------

BaseOptions = mp.tasks.BaseOptions
PoseLandmarker = mp.tasks.vision.PoseLandmarker
PoseLandmarkerOptions = mp.tasks.vision.PoseLandmarkerOptions
RunningMode = mp.tasks.vision.RunningMode

options = PoseLandmarkerOptions(
    base_options=BaseOptions(
        model_asset_path=str(MODEL)
    ),
    running_mode=RunningMode.VIDEO,
    num_poses=1
)


# --------------------------------------------------
# 4. INITIALIZE CURL ANALYZER
# --------------------------------------------------

analyzer = BicepCurlAnalyzer()

start_time = time.monotonic()
last_timestamp = -1


# --------------------------------------------------
# 5. CAMERA SETUP
# --------------------------------------------------

if sys.platform == "darwin":
    cap = cv2.VideoCapture(0, cv2.CAP_AVFOUNDATION)
else:
    cap = cv2.VideoCapture(0, cv2.CAP_V4L2)

if not cap.isOpened():
    raise RuntimeError(
        "Could not open webcam. Check camera connection."
    )

print("Camera opened successfully.")
print("smartForm Bicep Curl Detection Started.")
print("Press ESC to exit.")


# --------------------------------------------------
# 6. LIVE BICEP CURL DETECTION
# --------------------------------------------------

try:
    with (
        PoseLandmarker.create_from_options(options) as landmarker,
        LOG.open("w", newline="") as output
    ):

        writer = csv.writer(output)

        writer.writerow([
            "elapsed_ms",
            "side",
            "elbow_angle_deg",
            "phase",
            "reps",
            "form_error",
            "valid_pose"
        ])

        while True:

            # Read webcam frame
            success, frame = cap.read()

            if not success:
                print("Could not read camera frame.")
                break

            # Convert BGR to RGB for MediaPipe
            rgb_frame = cv2.cvtColor(
                frame,
                cv2.COLOR_BGR2RGB
            )

            mp_image = mp.Image(
                image_format=mp.ImageFormat.SRGB,
                data=rgb_frame
            )

            # Generate increasing timestamps
            timestamp_ms = max(
                last_timestamp + 1,
                int((time.monotonic() - start_time) * 1000)
            )

            last_timestamp = timestamp_ms

            # Detect pose landmarks
            detection = landmarker.detect_for_video(
                mp_image,
                timestamp_ms
            )

            angle = None

            if detection.pose_landmarks:

                landmarks = detection.pose_landmarks[0]

                # Right arm landmarks
                shoulder = landmarks[12]
                elbow = landmarks[14]
                wrist = landmarks[16]

                # Verify landmark visibility
                valid_landmarks = all(
                    getattr(point, "visibility", 1.0) > 0.5
                    for point in (shoulder, elbow, wrist)
                )

                if valid_landmarks:

                    # Calculate elbow angle
                    angle = joint_angle(
                        shoulder,
                        elbow,
                        wrist
                    )

                    # Convert normalized coordinates
                    # to pixel positions
                    height, width = frame.shape[:2]

                    shoulder_point = (
                        int(shoulder.x * width),
                        int(shoulder.y * height)
                    )

                    elbow_point = (
                        int(elbow.x * width),
                        int(elbow.y * height)
                    )

                    wrist_point = (
                        int(wrist.x * width),
                        int(wrist.y * height)
                    )

                    # Draw arm connections
                    cv2.line(
                        frame,
                        shoulder_point,
                        elbow_point,
                        (0, 255, 0),
                        3
                    )

                    cv2.line(
                        frame,
                        elbow_point,
                        wrist_point,
                        (0, 255, 0),
                        3
                    )

                    # Draw shoulder, elbow and wrist
                    for point in (
                        shoulder_point,
                        elbow_point,
                        wrist_point
                    ):
                        cv2.circle(
                            frame,
                            point,
                            6,
                            (0, 255, 0),
                            -1
                        )

            # --------------------------------------
            # ANALYZE REPETITIONS
            # --------------------------------------

            result = analyzer.update_angle(angle)

            # Voice announcement after completed rep
            if result.reps > last_rep_count:

                last_rep_count = result.reps

                speak(
                    f"Rep {result.reps} completed."
                )

            # --------------------------------------
            # ON-SCREEN FEEDBACK
            # --------------------------------------

            cv2.putText(
                frame,
                f"smartForm | BICEP CURLS | REPS: {result.reps}",
                (20, 40),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                (0, 255, 0),
                2
            )

            if result.angle is not None:
                angle_text = (
                    f"Elbow Angle: {result.angle:.1f} deg"
                )
            else:
                angle_text = "Elbow Angle: Unavailable"

            cv2.putText(
                frame,
                angle_text,
                (20, 80),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                (255, 255, 255),
                2
            )

            cv2.putText(
                frame,
                f"Phase: {result.phase}",
                (20, 120),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                (0, 255, 255),
                2
            )

            if result.angle is None:
                feedback = "Position arm in camera"

            elif result.form_error == "upper_arm_swing":
                feedback = "Keep upper arm steady"

            else:
                feedback = "Tracking curl"

            cv2.putText(
                frame,
                f"Feedback: {feedback}",
                (20, 160),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                (255, 255, 255),
                2
            )

            # --------------------------------------
            # CSV LOGGING
            # --------------------------------------

            writer.writerow([
                timestamp_ms,
                "right",
                (
                    round(result.angle, 2)
                    if result.angle is not None
                    else ""
                ),
                result.phase,
                result.reps,
                result.form_error or "",
                result.angle is not None
            ])

            # Display live video
            cv2.imshow(
                "smartForm - Bicep Curl Checker",
                frame
            )

            # ESC to exit
            if cv2.waitKey(1) & 0xFF == 27:
                break

finally:

    cap.release()
    cv2.destroyAllWindows()

    if voice_process is not None:
        if voice_process.poll() is None:
            voice_process.terminate()

    print("Bicep Curl Detection Stopped.")
    print(f"Results saved to: {LOG}")
