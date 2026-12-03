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
