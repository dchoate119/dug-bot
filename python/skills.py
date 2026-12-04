"""Skills the LLM can call. Stubs for now: they only log the call."""
from arduino.app_bricks.llm import tool


@tool
def led_text(text: str) -> str:
    """Scroll text on the LED matrix."""
    print(f"SKILL led_text({text!r})")
    return "done"


@tool
def mqtt_reply(message: str) -> str:
    """Send a message back to the user over MQTT."""
    print(f"SKILL mqtt_reply({message!r})")
    return "sent"


@tool
def get_yaw() -> float:
    """Get the robot's current heading (yaw) in degrees."""
    print("SKILL get_yaw()")
    return 42.0  # fake until the IMU is wired in


@tool
def cannot_do(reason: str) -> str:
    """Use when no other skill can do the request. Explain why."""
    print(f"SKILL cannot_do({reason!r})")
    return "reported"


@tool
def drive(speed: float, seconds: float) -> str:
    """Drive straight. speed from -1 (full reverse) to 1 (full forward)."""
    print(f"SKILL drive({speed}, {seconds})")
    return "done"


@tool
def turn(degrees: float) -> str:
    """Turn in place. Positive degrees turn left, negative turn right."""
    print(f"SKILL turn({degrees})")
    return "done"


@tool
def stop() -> str:
    """Stop all motion."""
    print("SKILL stop()")
    return "stopped"
