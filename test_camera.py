
import cv2
from smartform_camera import open_camera

camera = open_camera()

try:
    while True:
        success, frame = camera.read()

        if not success:
            break

        cv2.imshow("SmartForm - Camera Test", frame)

        if cv2.waitKey(1) & 0xFF == 27:
            break

finally:
    camera.release()
    cv2.destroyAllWindows()
