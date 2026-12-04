import json
import re
import time
from pathlib import Path

from arduino.app_utils import App

from brain import llm

TESTS = Path(__file__).parent.parent / "tests" / "commands.json"


def run_tests():
    tests = json.loads(TESTS.read_text())
    passed = 0
    for t in tests:
        start = time.time()
        reply = llm.chat(t["command"])
        got = re.findall(r"^\s*(\w+)\(", reply, re.MULTILINE)  # skill names, in order
        ok = got == t["expect"]
        passed += ok
        print(f"{'PASS' if ok else 'FAIL'} ({time.time() - start:.1f} s) {t['command']}")
        print(f"  got {got}, expected {t['expect']}")
    print(f"Score: {passed}/{len(tests)}")
    raise StopIteration  # run once


App.run(user_loop=run_tests)
