
"""
SmartForm - Local Web Application Backend

Connects the HTML/CSS/JavaScript frontend to
the existing Python exercise modules.

Runs locally on Windows, macOS and Raspberry Pi OS.
"""

import json
import os
import signal
import subprocess
import sys
import threading
import webbrowser

from http.server import (
    BaseHTTPRequestHandler,
    ThreadingHTTPServer,
)
from pathlib import Path


ROOT = Path(__file__).resolve().parent
FRONTEND = ROOT / "frontend"

HOST = "127.0.0.1"
PORT = 8765

EXERCISES = {
    "squats": (
        ROOT / "Squat_Detection"
        / "Squat_Detection_Realtime.py"
    ),
    "lunges": (
        ROOT / "standing_lunges"
        / "main.py"
    ),
    "bicep-curls": (
        ROOT / "bicep_curls"
        / "run_bicep_curls.py"
    ),
}

NAMES = {
    "squats": "Squats",
    "lunges": "Lunges",
    "bicep-curls": "Bicep Curls",
}

STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": (
        "index.html",
        "text/html; charset=utf-8"
    ),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/script.js": (
        "script.js",
        "application/javascript; charset=utf-8"
    ),
}

process = None
active_exercise = None
process_lock = threading.Lock()


# ----------------------------------
# MANAGE EXERCISE PROCESSES
# ----------------------------------

def get_status():
    global process, active_exercise

    with process_lock:
        if process is not None and process.poll() is not None:
            process = None
            active_exercise = None

        return {
            "running": process is not None,
            "exercise": active_exercise,
            "name": (
                NAMES.get(active_exercise)
                if active_exercise
                else None
            ),
        }


def start_exercise(exercise):
    global process, active_exercise

    if exercise not in EXERCISES:
        return False, "Unknown exercise"

    script = EXERCISES[exercise]

    if not script.is_file():
        return False, f"Missing file: {script.name}"

    with process_lock:
        if process is not None:
            if process.poll() is None:
                return False, "Stop the current exercise first"

            process = None
            active_exercise = None

        options = {}

        if os.name == "posix":
            options["start_new_session"] = True

        try:
            process = subprocess.Popen(
                [sys.executable, str(script)],
                cwd=str(ROOT),
                **options
            )

            active_exercise = exercise

            print(f"Started: {NAMES[exercise]}")
            return True, f"{NAMES[exercise]} started"

        except OSError as error:
            process = None
            active_exercise = None
            return False, str(error)


def stop_exercise():
    global process, active_exercise

    with process_lock:
        if process is None:
            active_exercise = None
            return True, "No exercise is running"

        if process.poll() is not None:
            process = None
            active_exercise = None
            return True, "Session ended"

        try:
            # Request a clean shutdown so existing
            # finally blocks release the webcam.
            if os.name == "posix":
                os.killpg(process.pid, signal.SIGINT)
            else:
                process.terminate()

            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                if os.name == "posix":
                    os.killpg(process.pid, signal.SIGKILL)
                else:
                    process.kill()

                process.wait()

        except ProcessLookupError:
            pass

        except OSError as error:
            return False, f"Could not stop exercise: {error}"

        process = None
        active_exercise = None

        print("Exercise stopped")
        return True, "Session stopped. Choose another exercise."


# ----------------------------------
# HTTP REQUEST HANDLER
# ----------------------------------

class SmartFormHandler(BaseHTTPRequestHandler):

    def send_json(self, payload, status=200):
        body = json.dumps(payload).encode("utf-8")

        self.send_response(status)
        self.send_header(
            "Content-Type",
            "application/json; charset=utf-8"
        )
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?", 1)[0]

        if path == "/api/status":
            self.send_json(get_status())
            return

        if path not in STATIC_FILES:
            self.send_error(404, "Not found")
            return

        filename, content_type = STATIC_FILES[path]
        file_path = FRONTEND / filename

        if not file_path.is_file():
            self.send_error(
                404,
                f"Frontend file missing: {filename}"
            )
            return

        data = file_path.read_bytes()

        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        # Only accept commands from our own local page.
        origin = self.headers.get("Origin")

        allowed_origin = f"http://{HOST}:{PORT}"

        if origin and origin != allowed_origin:
            self.send_json(
                {"success": False, "message": "Invalid origin"},
                403
            )
            return

        if self.path not in (
            "/api/start",
            "/api/stop",
        ):
            self.send_json(
                {"success": False, "message": "Not found"},
                404
            )
            return

        try:
            size = int(
                self.headers.get("Content-Length", "0")
            )

            if size < 0 or size > 2048:
                raise ValueError("Invalid request size")

            raw = self.rfile.read(size)

            data = json.loads(
                raw.decode("utf-8") if raw else "{}"
            )

            if not isinstance(data, dict):
                raise ValueError("Expected JSON object")

        except (ValueError, UnicodeDecodeError):
            self.send_json(
                {"success": False, "message": "Invalid request"},
                400
            )
            return

        if self.path == "/api/start":
            success, message = start_exercise(
                data.get("exercise")
            )
        else:
            success, message = stop_exercise()

        self.send_json(
            {
                "success": success,
                "message": message,
                **get_status(),
            },
            200 if success else 409
        )


# ----------------------------------
# START SMARTFORM
# ----------------------------------

def main():
    if not FRONTEND.joinpath("index.html").is_file():
        raise FileNotFoundError(
            "Missing frontend/index.html"
        )

    server = ThreadingHTTPServer(
        (HOST, PORT),
        SmartFormHandler
    )

    url = f"http://{HOST}:{PORT}/"

    print()
    print("====================================")
    print("             SmartForm              ")
    print("====================================")
    print(f"Open: {url}")
    print("Press Control+C to close SmartForm.")
    print()

    threading.Timer(
        0.5,
        lambda: webbrowser.open(url)
    ).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nClosing SmartForm...")
    finally:
        stop_exercise()
        server.server_close()


if __name__ == "__main__":
    main()
