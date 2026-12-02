
"""
SmartForm - Shared Camera System

Supports Raspberry Pi OS, Windows, and macOS.
"""

import cv2


def open_camera(camera_index=None):
    """
    Open a webcam.

    If an index is specified, use that camera.
    Otherwise, try available camera indexes.
    """

    indexes = (
        [camera_index]
        if camera_index is not None
        else [0, 1, 2, 3]
    )

    for index in indexes:
        print(f"SmartForm: Trying camera {index}")

        camera = cv2.VideoCapture(index, cv2.CAP_ANY)

        if not camera.isOpened():
            camera.release()
            continue

        camera.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

        success, frame = camera.read()

        if success and frame is not None:
            print(f"SmartForm: Camera {index} connected")
            return camera

        camera.release()

    raise RuntimeError(
        "SmartForm could not open a webcam. "
        "Check the camera connection and permissions."
    )
