import base64
import queue
import threading
import time

import cv2
from arduino.app_bricks.web_ui import WebUI
from arduino.app_peripherals.camera import Camera
from arduino.app_utils import App

import mqtt_link
import skills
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
        time.sleep(0.1)
    call("drive", 0, 0)


def on_test_drive(sid, data):
    threading.Thread(target=test_drive, args=(int(data["left"]), int(data["right"])), daemon=True).start()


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


def camera_loop():
    """Send camera frames to the page. Runs in its own thread so the LLM doesn't stall it."""
    try:
        camera = Camera(resolution=(640, 480), fps=15)
        camera.start()
    except Exception as e:
        print(f"No camera: {e}")
        return
    while True:
        frame = camera.capture()
        if frame is None:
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


threading.Thread(target=camera_loop, daemon=True).start()
threading.Thread(target=imu_loop, daemon=True).start()
try:
    App.run(user_loop=loop)
finally:
    call("drive", 0, 0)
