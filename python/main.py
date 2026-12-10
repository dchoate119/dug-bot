import base64
import queue
import threading
import time

import cv2
from arduino.app_bricks.video_objectdetection import VideoObjectDetection
from arduino.app_bricks.web_ui import WebUI
from arduino.app_peripherals.camera import Camera
from arduino.app_utils import App

import follow
import mqtt_link
import skills
import brain
from brain import run
from hw import call

ui = WebUI()
ui.on_message("cmd", lambda sid, data: mqtt_link.commands.put(("web", data.get("text", ""))))

# --- Hardware test panel ------------------------------------------------------
def test_drive(left, right, seconds=1.0):
    """Drive for a set time, resending faster than the sketch's 200 ms watchdog."""
    print(f"TEST drive({left}, {right}) for {seconds} s")
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        call("drive", left, right)
        time.sleep(max(0.0, min(0.1, end - time.monotonic())))
    call("drive", 0, 0)


def on_test_drive(sid, data):
    threading.Thread(target=test_drive, args=(int(data["left"]), int(data["right"]), float(data.get("seconds", 1.0))), daemon=True).start()


def on_test_servo(sid, data):
    print(f"TEST servo({data['angle']})")
    call("servo", int(data["angle"]))


def imu_loop():
    """Send IMU readings to the page 5 times a second."""
    print(f"IMU: {call('imu_check')}")
    while True:
        ui.send_message("imu", {"values": call("imu_read"), "yaw": round(call("yaw"), 1)})
        time.sleep(0.2)


ui.on_message("test_drive", on_test_drive)
ui.on_message("test_servo", on_test_servo)
ui.on_message("test_follow", lambda sid, data: follow.start() if data.get("on") else follow.stop())


# One camera, shared: the detector Brick starts it and reads it, the page thread reads it too
camera = Camera(resolution=(640, 480), fps=15)
detector = VideoObjectDetection(camera=camera, confidence=0.4, camera_preview=True)  # preview: frames for the color check


class DetectorCamera:
    """The detector's view of the camera: no frames while the LLM runs (unless following), so it frees its CPU core."""
    def __init__(self, cam):
        self._cam = cam

    def capture(self):
        if brain.busy.is_set() and not follow._running:
            return None  # the Brick sleeps briefly and asks again
        return self._cam.capture()

    def __getattr__(self, name):
        return getattr(self._cam, name)


detector._camera = DetectorCamera(camera)  # the Brick reads self._camera on every frame

det_times = []   # callback times in the last second, for the detection rate
last_print = 0.0


def on_detections(detections, frame=None):  # the Brick passes the JPEG frame to a parameter named "frame"
    """Step 1 test: log people boxes and the detection rate, at most twice a second."""
    global last_print
    now = time.monotonic()
    scores = follow.update(detections, frame)  # color score per person, None when not following a color
    det_times.append(now)
    while det_times[0] < now - 1:
        det_times.pop(0)
    boxes_for_page = [
        {"label": "person" if scores is None else f"{follow._color} {scores[i]:.2f}", "conf": round(p["confidence"], 2),
         **dict(zip(("x1", "y1", "x2", "y2"), (round(v) for v in p["bounding_box_xyxy"])))}
        for i, p in enumerate(detections.get("person", []))
    ]
    ui.send_message("boxes", {"boxes": boxes_for_page})
    if now - last_print < 0.5:
        return
    last_print = now
    people = detections.get("person", [])
    boxes = ", ".join(
        f"{tuple(round(v) for v in p['bounding_box_xyxy'])} h={round(p['bounding_box_xyxy'][3] - p['bounding_box_xyxy'][1])} c={p['confidence']:.2f}"
        for p in people
    )
    print(f"DET {len(det_times)}/s people={len(people)} {boxes} others={[k for k in detections if k != 'person']}")


detector.on_detect_all(on_detections)


def camera_loop():
    """Send camera frames to the page. Runs in its own thread so the LLM doesn't stall it."""
    while True:
        try:
            frame = camera.capture()
        except Exception as e:  # camera not started by the Brick yet
            print(f"Camera: {e}")
            time.sleep(1)
            continue
        if frame is None:
            time.sleep(0.02)
            continue
        ok, jpeg = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 70])
        if ok:
            ui.send_message("frame", {"jpeg": base64.b64encode(jpeg.tobytes()).decode()})


count = 0  # numbers the log entries on the page
# Commands run one at a time, so a reply always belongs to the current entry
mqtt_link.on_publish = lambda text: ui.send_message("reply", {"id": count, "text": text})
skills.on_led_text = lambda text: ui.send_message("led", {"text": text})


def loop():
    try:
        source, command = mqtt_link.commands.get(timeout=1)  # timeout so the app can still stop
    except queue.Empty:
        return
    global count
    count += 1
    print(f"COMMAND [{source}] {command!r}")
    entry = {"id": count, "source": source, "command": command}
    ui.send_message("log", {**entry, "plan": "thinking…"})
    ui.send_message("log", {**entry, "plan": run(command)})  # same id: the page updates the entry


threading.Thread(target=brain.warm_up, daemon=True).start()
threading.Thread(target=camera_loop, daemon=True).start()
threading.Thread(target=imu_loop, daemon=True).start()
try:
    App.run(user_loop=loop)
finally:
    follow.stop()
