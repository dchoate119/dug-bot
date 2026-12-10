"""LLM setup: system prompt that asks for a plan of skill calls, then runs the plan."""
import ast
import threading
import time

from arduino.app_bricks.llm import LargeLanguageModel

import mqtt_link
import skills

SKILLS = {f.__name__: f for f in [skills.led_text, skills.mqtt_reply, skills.report_heading, skills.drive,
                                  skills.turn_left, skills.turn_right, skills.stop, skills.follow_me,
                                  skills.cannot_do]}

SYSTEM_PROMPT = """You are dug-bot, a small robot dog. You turn the user's request into skill calls.

Skills:
led_text(text) - scroll text on the LED matrix
mqtt_reply(message) - send a message back to the user
report_heading() - tell the user your heading (yaw)
drive(speed, seconds) - drive straight, speed -1 to 1
turn_left(degrees) - turn left in place
turn_right(degrees) - turn right in place
stop() - stop moving
follow_me(color) - follow a person; color of their clothes, or "" for anyone
cannot_do(reason) - use when no skill fits

Reply only with skill calls, one per line.

Examples:
User: Write Hi on the LED matrix and tell me when you are done.
led_text("Hi")
mqtt_reply("I am done")

User: Drive forward for 2 seconds.
drive(1, 2)

User: Turn left 90 degrees and report your heading.
turn_left(90)
report_heading()

User: What's your heading?
report_heading()

User: Follow me.
follow_me("")

User: Follow the blue sweatshirt.
follow_me("blue")

User: Stop.
stop()

User: Make me a sandwich.
cannot_do("I have no arms")"""

REPLYING = {"mqtt_reply", "report_heading", "cannot_do", "follow_me"}  # skills that already send a reply

llm = LargeLanguageModel(system_prompt=SYSTEM_PROMPT, temperature=0, max_tokens=100)
busy = threading.Event()  # set while the LLM runs; main.py pauses the detector to free its CPU core


def ask(text):
    busy.set()
    try:
        return llm.chat(text)
    finally:
        busy.clear()


def warm_up():
    """Run one throwaway chat so the server caches the system prompt (~50 s) before the first real command."""
    t = time.monotonic()
    ask("Stop.")
    print(f"LLM warm-up done in {time.monotonic() - t:.0f} s")


def run(command):
    """Ask the LLM for a plan, then run each valid skill call. Returns the plan text."""
    if command.strip().strip(".!").lower() == "stop":  # safety: never wait on the LLM to stop
        skills.stop()
        mqtt_link.publish("Stopped.")
        return "stop()  (direct, no LLM)"
    plan = ask(command)
    ran = []  # names of the skills that ran
    for line in plan.splitlines():
        try:
            call = ast.parse(line.strip(), mode="eval").body  # parse only, never executes
            name = call.func.id
            if name not in SKILLS:
                raise ValueError("unknown skill")
            args = [ast.literal_eval(a) for a in call.args]
            SKILLS[name](*args)
            ran.append(name)
        except Exception as e:
            if line.strip():
                print(f"SKIP {line.strip()!r}: {e}")
    # Always answer: if the plan did things but never replied, say so from code
    if ran and not set(ran) & REPLYING:
        mqtt_link.publish("Done!")
    return plan
