import time

from arduino.app_bricks.llm import LargeLanguageModel
from arduino.app_utils import App

from skills import led_text, mqtt_reply

llm = LargeLanguageModel(temperature=0, max_tokens=100, tools=[led_text, mqtt_reply])


def run_once():
    start = time.time()
    reply = llm.chat("Write Hi on the LED matrix and then tell me over MQTT that you are done.")
    print(f"Reply ({time.time() - start:.1f} s): {reply}")
    raise StopIteration  # run once


App.run(user_loop=run_once)
