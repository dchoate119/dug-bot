import queue

from arduino.app_utils import App

import mqtt_link
from brain import run


def loop():
    try:
        command = mqtt_link.commands.get(timeout=1)  # timeout so the app can still stop
    except queue.Empty:
        return
    print(f"COMMAND {command!r}")
    run(command)


App.run(user_loop=loop)
