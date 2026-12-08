# dug-bot

An LLM-powered tracker robot inspired by Dug from *Up*. It takes plain-English
commands over MQTT ("follow the person in the red sweatshirt"), runs them
through an LLM on the UNO Q, does the task and reports back.


## How it works

```
MQTT cmd / WebUI ─→ command queue → main.py → LLM Brick → plan (skill calls as text) → brain.run() → skills → MQTT reply + WebUI
```

- MQTT: broker `test.mosquitto.org`, commands on `ME193/q/daniel/cmd`, replies on `ME193/q/daniel/reply`.
- WebUI (`http://<board-ip>:7000`): chat with commands, replies and plans from both sources; camera feed; yaw compass; drive and servo test buttons.

- The LLM writes its whole plan in one go, one skill call per line. `brain.run()` reads the lines and runs them; the model's text is never executed as code.
- Following a person is a fast control loop that doesn't use the LLM.
- `/status` is answered directly by the app, without the LLM.

## Open questions

- `/status` topic
- Pan actuator for the rotating camera base: servo or stepper

## LLM

Arduino's LLM Brick (`arduino:llm`) runs llama.cpp on the board. We use **Qwen3.5-0.8B**.

| Model | File | RAM |
| --- | --- | --- |
| **Qwen3.5-0.8B (Q4_0)** | 507 MB | ~420–500 MB (measured) |
| Gemma 3 1B (Q4_0) | 722 MB | ~0.8–1.0 GB (estimate) |

## Skills

| Skill | What it does | Phase |
| --- | --- | --- |
| `mqtt_reply(message)` | Send a message back | 2 |
| `led_text(text)` | Scroll text on the LED matrix | 2 |
| `report_heading()` | Send the current IMU heading back | 2 |
| `cannot_do(reason)` | Explain why a request can't be done | 2 |
| `drive(speed, seconds)` | Drive forward or back | 2 |
| `turn_left(degrees)` / `turn_right(degrees)` | Turn in place using IMU yaw | 2 |
| `stop()` | Stop all motion | 2 |
| `follow(target, color)` | Follow a matching person or object | 3 |
| `look_for(target, color)` | Scan; report if found and at what heading | 3 |
| `list_objects()` | What the camera sees now | 3 |
| `led_face(expression)` | Happy, thinking, lost, alert | 4 |
| `guard(target, color)` | Alert over MQTT when the target appears | 4 |
| `go_back()` | Retrace the path using the IMU | 4 |
| `pan(angle)` | Point the camera on its rotating base | 5 |

## Code breakdown (planned)

```
dug-bot/
├── app.yaml            Bricks: llm (phase 1), video_object_detection (3), web_ui (4)
├── python/
│   ├── main.py         Entry point: starts everything, App.run() in try/finally (motors off)
│   ├── mqtt_link.py    Connect to the broker, queue commands, publish replies (/status later)
│   ├── hw.py           Locked Bridge calls to the sketch
│   ├── brain.py        LLM Brick setup, system prompt, reading and running the plan
│   ├── skills.py       The skill functions the LLM can call
│   ├── vision.py       Detector callback, torso color check, current target
│   ├── follow.py       Follow controller: steering, distance, lost-target search
│   └── status.py       What the bot is doing now, for /status
├── sketch/
│   ├── sketch.ino      Bridge functions: drive, servo, IMU reads, yaw; later led_text, led_face, pan
│   └── sketch.yaml
├── tests/
│   └── commands.json   Test commands with the expected skill calls (phase 1)
└── assets/
    └── index.html      WebUI page (replaces the planned laptop MQTT client)
```

Wiring: motors D5/D6 (left), D3/D10 (right); MG995 servo D9; MPU-6050 on SDA D20 / SCL D21.

Rotating camera base (phase 5): `follow.py` splits into a fast camera loop that
pans to keep the target centred, and a slower body loop that turns until the
pan angle is back to zero. Target heading = IMU yaw + pan angle.

## Checklist

### Phase 0: Setup
- [x] Create the app in App Lab
- [x] Create the repo and add it as a submodule
- [x] Check board resources (3.6 GB RAM, 4 cores, 14 GB disk free)

### Phase 1: LLM
- [x] Add the LLM Brick; download Qwen3.5-0.8B
- [x] Hello test: one `chat()` call, log the reply and time
- [x] Stub skills that only log their calls
- [x] System prompt: skill list, one rule, 3 examples
- [x] `tests/commands.json`: easy, multi-step and impossible commands
- [x] Test on Qwen3.5-0.8B and Gemma 3 1B
- [x] Pick the model: Qwen3.5-0.8B
- [x] `brain.run()`: read the plan, skip bad lines, run skills

**Pass (met):** correct skill calls apart from harmless extra replies; "play a song" → `cannot_do`.

### Phase 2: Basic skills
- [x] MQTT: cmd and reply topics
- [ ] `/status`
- [x] `mqtt_reply`, `cannot_do` (cannot_do now replies over MQTT)
- [x] WebUI: chat log with replies and plans, camera, yaw, hardware test panel
- [x] Sketch: drive, servo, IMU (all tested on the robot)
- [x] `get_yaw`: gyro z integrated in the sketch at 200 Hz, bias calibrated at startup
- [ ] `drive`, `stop` skills on the real motors
- [ ] `turn_left`, `turn_right` using yaw
- [ ] `led_text` (sketch + Bridge)
- [x] Safety: motors stop on shutdown, 200 ms watchdog in the sketch

**Side note: LLM reliability (on hold).** Qwen3.5-0.8B gets the skill and numbers
right for real commands but can't tell when nothing fits ("play me a song" →
drive and turns) and keeps adding lines. Prompt tweaks only move the errors
around (the "only say you did something…" rule broke "tell me your yaw"). The
board only has this model and Gemma 3 1B. Planned fix, tested on the board:
1. A llama.cpp grammar forces valid skill-call lines, at most 2 (no junk like `yaw 0`).
2. A keyword check: a step only runs if the command has a matching word
   (motion words for drive/turn/stop, yaw/heading for `report_heading`,
   LED/show/write for `led_text`); otherwise reply "Sorry, I can't do that."
3. Code writes the replies from what actually ran; `mqtt_reply` leaves the LLM's skill list.
4. Every failed command goes in `tests/commands.json`; score each change on the whole set.

**Pass:** "write Hi on the LED matrix and tell me over MQTT that it's done" works; "what's your yaw?" returns a number; `/status` replies instantly; "play a song" returns a reason.

### Phase 3: Follow
- [ ] Vision test: detector Brick with `camera_preview`, log detections/second
- [ ] Check box coordinates match the frame size
- [ ] Red-torso HSV check, tuned for room lighting
- [ ] Build the chassis: motors, webcam, IMU, battery
- [ ] Follow controller: keep the target centred, box height sets distance
- [ ] Lost target: stop, slow spin search, timeout
- [ ] `follow`, `look_for`, `list_objects`; `/status` shows the target
- [ ] RAM check with everything running

**Pass:** picks the red-sweatshirt person out of two, follows them at ~1–2 m, stops on command, reports its yaw.

### Phase 4: Extras
- [ ] `led_face` (our own Dug-style art)
- [ ] WebUI dashboard: detection boxes on the camera feed (feed, command, plan and yaw done in phase 2)
- [ ] `guard` mode
- [ ] `go_back` breadcrumb trail
- [ ] Shake to stop (IMU)

**Pass:** each extra works in a demo without breaking the phase 2–3 tests.

### Phase 5: Stretch, rotating camera base
- [ ] Choose the pan actuator (servo or stepper) and mount
- [ ] `pan(angle)` in the sketch, with angle limits
- [ ] Camera loop: pan to keep the target centred
- [ ] Body loop: turn to bring the pan angle back to zero; drive for distance
- [ ] Target heading = IMU yaw + pan angle (for `/status`, `look_for`, `guard`)
- [ ] `look_for` scans with the pan base before spinning the body

**Pass:** the camera keeps a fast-moving target in frame while the body catches up.
