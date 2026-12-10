"""Calls to the sketch. One lock, because the page, the IMU thread and the skills all use the Bridge."""

import threading

from arduino.app_utils import Bridge

_lock = threading.Lock()

LEFT_GAIN = 1.1   # motor trim: left is weaker than right
RIGHT_GAIN = 0.8


def _clamp(pwm):
    return int(max(-255, min(255, pwm)))


def call(name, *args):
    if name == "drive":
        left, right = args
        args = (_clamp(left * LEFT_GAIN), _clamp(right * RIGHT_GAIN))
    with _lock:
        return Bridge.call(name, *args)
