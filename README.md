# SmartForm
### Smart Workout Form and Feedback

# Project Overview
SmartForm is a Raspberry Pi 5-based exercise monitoring
system that uses computer vision to track workout form,
count repetitions, and provide real-time feedback.

The system supports three exercises:
- Squats
- Standing Lunges
- Bicep Curls

# Technologies Used
- Python
- OpenCV
- MediaPipe Pose Landmarker
  
# Current Progress
- Implemented webcam-based pose detection.
- Implemented left and right knee-angle calculations.
- Developed basic squat movement phase detection (standing, going down, bottom, and going up).
- Added CSV logging to record knee angles and squat phases.
- Tested squat detection using multiple repetitions.
  
# How to Run
1. Install Python and connect a webcam.
2. Install the required libraries using python -m pip install -r requirements.txt.
3. Download the MediaPipe Pose Landmarker Full model and save it as pose_landmarker_full.task in the project folder.
4. Run python Both Angles with Phases.py.
5. Stand where your body is visible to the camera and perform squats.
6. Press ESC to close the program.

# Next Steps
- Implement automatic squat repetition counting.
- Improve squat-phase detection reliability.
- Develop exercise form-error detection.
- Add real-time corrective feedback.
- Test system performance and explore Raspberry Pi integration.
  
# Project Status
Development and testing are ongoing
