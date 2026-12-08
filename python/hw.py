"""Calls to the sketch. One lock, because the page, the IMU thread and the skills all use the Bridge."""

import threading

from arduino.app_utils import Bridge

_lock = threading.Lock()


def call(name, *args):
    with _lock:
        return Bridge.call(name, *args)
