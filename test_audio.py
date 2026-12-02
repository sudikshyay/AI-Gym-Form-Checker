
import time
from smartform_audio import SmartFormAudio

audio = SmartFormAudio(cooldown=0)

try:
    audio.speak("Welcome to SmartForm")
    time.sleep(3)

    audio.speak("Rep one completed")
    time.sleep(3)

    audio.speak("Keep your upper arm steady")
    time.sleep(3)

finally:
    audio.close()
