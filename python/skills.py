"""Skills the LLM can call. Stubs for now, except mqtt_reply, which publishes."""

import mqtt_link


def led_text(text: str) -> str:
    """Scroll text on the LED matrix."""
    print(f"SKILL led_text({text!r})")
    return "done"


def mqtt_reply(message: str) -> str:
    """Send a message back to the user over MQTT."""
    print(f"SKILL mqtt_reply({message!r})")
    mqtt_link.publish(message)
    return "sent"


def get_yaw() -> float:
    """Get the robot's current heading (yaw) in degrees."""
    print("SKILL get_yaw()")
    return 42.0  # fake until the IMU is wired in


def report_heading() -> str:
    """Send the robot's current heading back to the user over MQTT."""
    return mqtt_reply(f"My heading is {get_yaw()}")


def cannot_do(reason: str) -> str:
    """Use when no other skill can do the request. Explain why."""
    print(f"SKILL cannot_do({reason!r})")
    return "reported"


def drive(speed: float, seconds: float) -> str:
    """Drive straight. speed from -1 (full reverse) to 1 (full forward)."""
    print(f"SKILL drive({speed}, {seconds})")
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
    return "stopped"
