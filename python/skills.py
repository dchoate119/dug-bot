"""Skills the LLM can call. Turn skills are still stubs that only log."""

import time

import mqtt_link
from hw import call


on_led_text = None  # main.py sets this to mirror the matrix on the page


def led_text(text: str) -> str:
    """Scroll text on the LED matrix."""
    print(f"SKILL led_text({text!r})")
    text = str(text)[:60]
    call("led_text", text)  # the sketch scrolls it on its own; returns at once
    if on_led_text:
        on_led_text(text)
    return "done"


def mqtt_reply(message: str) -> str:
    """Send a message back to the user over MQTT."""
    print(f"SKILL mqtt_reply({message!r})")
    mqtt_link.publish(message)
    return "sent"


def get_yaw() -> float:
    """Get the robot's current heading (yaw) in degrees."""
    print("SKILL get_yaw()")
    return round(call("yaw") % 360, 1)  # the sketch tracks yaw; left turns increase it


def report_heading() -> str:
    """Send the robot's current heading back to the user over MQTT."""
    return mqtt_reply(f"My heading is {get_yaw()}")


def cannot_do(reason: str) -> str:
    """Use when no other skill can do the request. Explain why."""
    print(f"SKILL cannot_do({reason!r})")
    mqtt_reply(f"I can't do that: {reason}")
    return "reported"


MAX_DRIVE_S = 5  # cap so a bad plan can't run the robot away; commands run one at a time


def drive(speed: float, seconds: float) -> str:
    """Drive straight. speed from -1 (full reverse) to 1 (full forward)."""
    print(f"SKILL drive({speed}, {seconds})")
    pwm = int(max(-1.0, min(1.0, float(speed))) * 255)
    end = time.monotonic() + max(0.0, min(float(seconds), MAX_DRIVE_S))
    while time.monotonic() < end:
        call("drive", pwm, pwm)  # resend faster than the sketch's 200 ms watchdog
        time.sleep(0.1)
    call("drive", 0, 0)
    return "done"


def turn_left(degrees: float) -> str:
    """Turn left in place."""
    print(f"SKILL turn_left({degrees})")
    return "done"


def turn_right(degrees: float) -> str:
    """Turn right in place."""
    print(f"SKILL turn_right({degrees})")
    return "done"


def stop() -> str:
    """Stop all motion."""
    print("SKILL stop()")
    call("drive", 0, 0)
    return "stopped"
