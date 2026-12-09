"""Skills the LLM can call."""

import time

import color
import follow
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


TURN_PWM = 150        # spin power, same as the test buttons
TURN_EARLY_DEG = 0    # stop this many degrees early to cancel overshoot; set from the TURN logs
MAX_TURN_S = 6        # give up if the yaw never gets there (wheels slipping, IMU trouble)


def _turn(degrees, sign):
    """Spin in place until yaw has changed by degrees. sign +1 = left (yaw goes up), -1 = right."""
    degrees = max(0.0, min(float(degrees), 720.0))
    start = call("yaw")  # raw, not wrapped to 0-360, so the difference is simple
    goal = max(0.0, degrees - TURN_EARLY_DEG)
    end = time.monotonic() + MAX_TURN_S
    turned = 0.0
    while turned < goal and time.monotonic() < end:
        call("drive", -sign * TURN_PWM, sign * TURN_PWM)  # left: left wheel back, right wheel forward
        time.sleep(0.02)
        turned = sign * (call("yaw") - start)
    call("drive", 0, 0)
    time.sleep(0.3)  # let it coast to a stop, then measure overshoot
    final = sign * (call("yaw") - start)
    timed_out = turned < goal
    print(f"TURN asked {degrees:.0f}, turned {final:.1f} (overshoot {final - degrees:+.1f})"
          + (" TIMED OUT" if timed_out else ""))
    return "timed out" if timed_out else "done"


def turn_left(degrees: float) -> str:
    """Turn left in place."""
    print(f"SKILL turn_left({degrees})")
    return _turn(degrees, +1)


def turn_right(degrees: float) -> str:
    """Turn right in place."""
    print(f"SKILL turn_right({degrees})")
    return _turn(degrees, -1)


def stop() -> str:
    """Stop all motion."""
    print("SKILL stop()")
    follow.stop()
    call("drive", 0, 0)
    return "stopped"


def follow_me(color_name: str = "") -> str:
    """Follow a person until stop(); with a color, the person wearing it."""
    print(f"SKILL follow_me({color_name!r})")
    name = color.parse(color_name) if color_name else None
    if color_name and name is None:
        mqtt_link.publish(f"I can't see the color {color_name!r}, so I'll follow anyone.")
    follow.start(name)
    mqtt_link.publish(f"Looking for the {name} shirt..." if name else "Looking for you...")
    return "following"
