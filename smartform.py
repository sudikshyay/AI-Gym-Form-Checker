
"""SmartForm - Smart Workout Form and Feedback."""

import os
import signal
import subprocess
import sys
import tkinter as tk
from pathlib import Path

ROOT = Path(__file__).resolve().parent

EXERCISES = {
    "Squats": ROOT / "Squat_Detection" / "Squat_Detection_Realtime.py",
    "Lunges": ROOT / "standing_lunges" / "main.py",
    "Bicep Curls": ROOT / "bicep_curls" / "run_bicep_curls.py",
}

process = None


def start_exercise(name):
    global process

    # Prevent two exercises using the camera together.
    if process is not None and process.poll() is None:
        status.config(
            text="Stop the current exercise first."
        )
        return

    script = EXERCISES[name]

    if not script.exists():
        status.config(text=f"Missing: {script.name}")
        return

    try:
        options = {}

        # Allow the exercise to receive a stop signal.
        if os.name == "posix":
            options["start_new_session"] = True
        elif os.name == "nt":
            options["creationflags"] = (
                subprocess.CREATE_NEW_PROCESS_GROUP
            )

        process = subprocess.Popen(
            [sys.executable, str(script)],
            cwd=str(ROOT),
            **options
        )

        status.config(text=f"Running: {name}")

    except Exception as error:
        process = None
        status.config(text=f"Error: {error}")


def stop_exercise():
    global process

    if process is not None and process.poll() is None:
        try:
            if os.name == "posix":
                # Allows Python's finally block to
                # release the camera and close CSV files.
                os.killpg(process.pid, signal.SIGINT)
            else:
                process.terminate()

            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()

        except ProcessLookupError:
            pass
        except OSError as error:
            print("Stop error:", error)

    process = None
    status.config(text="Select an exercise to begin")


def check_process():
    global process

    if process is not None and process.poll() is not None:
        process = None
        status.config(text="Select an exercise to begin")

    window.after(400, check_process)


def close_app():
    stop_exercise()
    window.destroy()


# -----------------------------------------
# SMARTFORM HOME SCREEN
# -----------------------------------------

window = tk.Tk()
window.title("SmartForm")
window.geometry("650x560")
window.configure(bg="#142433")

tk.Label(
    window,
    text="SmartForm",
    font=("Arial", 34, "bold"),
    fg="white",
    bg="#142433"
).pack(pady=(35, 8))

tk.Label(
    window,
    text="Smart Workout Form and Feedback",
    font=("Arial", 15),
    fg="#B9CCD7",
    bg="#142433"
).pack(pady=(0, 25))

tk.Label(
    window,
    text="Select Your Exercise",
    font=("Arial", 16, "bold"),
    fg="white",
    bg="#142433"
).pack(pady=8)

for name in EXERCISES:
    tk.Button(
        window,
        text=name,
        font=("Arial", 16, "bold"),
        width=26,
        height=2,
        command=lambda n=name: start_exercise(n)
    ).pack(pady=7)

tk.Button(
    window,
    text="Stop Exercise / Back to Menu",
    font=("Arial", 13, "bold"),
    width=30,
    command=stop_exercise
).pack(pady=18)

status = tk.Label(
    window,
    text="Select an exercise to begin",
    font=("Arial", 12),
    fg="white",
    bg="#142433",
    wraplength=550
)
status.pack(pady=5)

window.protocol("WM_DELETE_WINDOW", close_app)
window.after(400, check_process)
window.mainloop()
