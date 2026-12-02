
"""
SmartForm - Cross-Platform Voice Feedback
Supports macOS, Windows, and Raspberry Pi OS.
"""

import shutil
import subprocess
import sys
import time


class SmartFormAudio:

    def __init__(self, enabled=True, cooldown=1.5):
        self.enabled = enabled
        self.cooldown = cooldown
        self.last_spoken = float("-inf")
        self.process = None

        if sys.platform == "darwin":
            self.engine = shutil.which("say")

        elif sys.platform == "win32":
            self.engine = (
                shutil.which("powershell.exe")
                or shutil.which("powershell")
            )

        else:
            self.engine = (
                shutil.which("espeak-ng")
                or shutil.which("espeak")
            )

        if self.enabled and not self.engine:
            print("SmartForm: Speech engine unavailable.")

    def speak(self, message):

        if not self.enabled or not self.engine:
            return False

        now = time.monotonic()

        if now - self.last_spoken < self.cooldown:
            return False

        if (
            self.process is not None
            and self.process.poll() is None
        ):
            return False

        message = str(message)

        if sys.platform == "win32":

            safe_message = message.replace("'", "''")

            script = (
                "Add-Type -AssemblyName System.Speech; "
                "$voice = New-Object "
                "System.Speech.Synthesis.SpeechSynthesizer; "
                f"$voice.Speak('{safe_message}'); "
                "$voice.Dispose()"
            )

            command = [
                self.engine,
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                script
            ]

        else:
            command = [self.engine, message]

        try:
            self.process = subprocess.Popen(
                command,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )

            self.last_spoken = now
            return True

        except OSError as error:
            print("SmartForm audio error:", error)
            return False

    def close(self):
        if (
            self.process is not None
            and self.process.poll() is None
        ):
            self.process.terminate()
            self.process.wait()
