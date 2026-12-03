import time

from arduino.app_bricks.llm import LargeLanguageModel
from arduino.app_utils import App

llm = LargeLanguageModel(temperature=0, max_tokens=100)  # deterministic, short replies


def hello():
    for i in range(2):  # 1st call includes model load, 2nd is reply only
        start = time.time()
        reply = llm.chat("Hi! Who are you?")
        print(f"Reply {i + 1} ({time.time() - start:.1f} s): {reply}")
    raise StopIteration  # run once


App.run(user_loop=hello)
