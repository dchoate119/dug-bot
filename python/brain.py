"""LLM setup: system prompt that asks for a plan of skill calls, then runs the plan."""
import ast

from arduino.app_bricks.llm import LargeLanguageModel

import skills

SKILLS = {f.__name__: f for f in [skills.led_text, skills.mqtt_reply, skills.drive,
                                  skills.turn_left, skills.turn_right, skills.stop,
                                  skills.cannot_do]}

SYSTEM_PROMPT = """You are dug-bot, a small robot dog. You turn the user's request into skill calls.

Skills:
led_text(text) - scroll text on the LED matrix
mqtt_reply(message) - send a message back to the user; write {yaw} to include your heading
drive(speed, seconds) - drive straight, speed -1 to 1
turn_left(degrees) - turn left in place
turn_right(degrees) - turn right in place
stop() - stop moving
cannot_do(reason) - use when no skill fits

Reply only with skill calls, one per line.

Examples:
User: Write Hi on the LED matrix and tell me when you are done.
led_text("Hi")
mqtt_reply("I am done")

User: Turn left 90 degrees and report your heading.
turn_left(90)
mqtt_reply("My heading is {yaw}")

User: Make me a sandwich.
cannot_do("I have no arms")"""

llm = LargeLanguageModel(system_prompt=SYSTEM_PROMPT, temperature=0, max_tokens=100)


def run(command):
    """Ask the LLM for a plan, then run each valid skill call. Returns the plan text."""
    plan = llm.chat(command)
    for line in plan.splitlines():
        try:
            call = ast.parse(line.strip(), mode="eval").body  # parse only, never executes
            name = call.func.id
            if name not in SKILLS:
                raise ValueError("unknown skill")
            args = [ast.literal_eval(a) for a in call.args]
            args = [a.replace("{yaw}", str(skills.get_yaw()))
                    if isinstance(a, str) and "{yaw}" in a else a for a in args]
            SKILLS[name](*args)
        except Exception as e:
            if line.strip():
                print(f"SKIP {line.strip()!r}: {e}")
    return plan
