import time

from arduino.app_bricks.llm import LargeLanguageModel
from arduino.app_utils import App

llm = LargeLanguageModel()


def hello():
    start = time.time()
    reply = llm.chat("Hi! Who are you?")
    print(f"Reply ({time.time() - start:.1f} s): {reply}")
    raise StopIteration  # run once


App.run(user_loop=hello)
