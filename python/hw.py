"""Calls to the sketch. One lock, because the page, the IMU thread and the skills all use the Bridge."""

import threading

from arduino.app_utils import Bridge

_lock = threading.Lock()

LEFT_GAIN = 1.1   # motor trim: left is weaker than right
RIGHT_GAIN = 0.8


def _trim(left, right):
    """Apply the gains; if a side goes past 255, scale both down so the left/right ratio holds."""
    left, right = left * LEFT_GAIN, right * RIGHT_GAIN
    scale = min(1.0, 255 / max(abs(left), abs(right), 1))
    return int(left * scale), int(right * scale)


def call(name, *args):
    if name == "drive":
        args = _trim(*args)
    with _lock:
        return Bridge.call(name, *args)
