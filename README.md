# dug-bot

An LLM-powered tracker robot inspired by Dug from *Up*. It takes plain-English
commands over MQTT ("follow the person in the red sweatshirt"), runs them
through an LLM on the UNO Q, does the task and reports back.


## How it works

```
MQTT cmd → main.py → LLM Brick → skill calls → MCU (motors, LED, IMU) / detector → MQTT reply
```

- The LLM only turns a command into skill calls. Following a person is a fast control loop that doesn't use the LLM.
- `/status` is answered directly by the app, without the LLM.
- Every skill call is checked before it runs. Unknown skills or bad arguments mean nothing runs.

## Open questions

- Exact reply and status MQTT topics
- Phase 1 accuracy target (set after the first model run)
- Pan actuator for the rotating camera base: servo or stepper

## LLM

Arduino's LLM Brick (`arduino:llm`) runs llama.cpp on the board. We test both UNO Q models and keep the better one:

| Model | File | Est. RAM |
| --- | --- | --- |
| Qwen3.5-0.8B (Q4_0) | 507 MB | ~0.6–0.8 GB |
| Gemma 3 1B (Q4_0) | 722 MB | ~0.8–1.0 GB |

Fallbacks: load our own GGUF into the Brick, or run llama.cpp ourselves.

## Skills

| Skill | What it does | Phase |
| --- | --- | --- |
| `mqtt_reply(message)` | Send a message back | 2 |
| `led_text(text)` | Scroll text on the LED matrix | 2 |
| `get_yaw()` | Current heading from the IMU | 2 |
| `cannot_do(reason)` | Explain why a request can't be done | 2 |
| `drive(speed, seconds)` | Drive forward or back | 2 |
| `turn(degrees)` | Turn in place using IMU yaw | 2 |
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
│   ├── mqtt_link.py    Connect to the broker, subscribe to cmd, publish replies and /status
│   ├── brain.py        LLM Brick setup, system prompt, tool calling, call validation
│   ├── skills.py       The skill functions the LLM can call
│   ├── vision.py       Detector callback, torso color check, current target
│   ├── follow.py       Follow controller: steering, distance, lost-target search
│   └── status.py       What the bot is doing now, for /status
├── sketch/
│   ├── sketch.ino      Bridge functions: drive, led_text, led_face, IMU reads, pan (phase 5)
│   └── sketch.yaml
├── tests/
│   └── commands.json   ~20 test commands with the expected skill calls (phase 1)
└── laptop/
    └── mqtt_client.py  Send commands and watch replies from the laptop
```

Rotating camera base (phase 5): `follow.py` splits into a fast camera loop that
pans to keep the target centred, and a slower body loop that turns until the
pan angle is back to zero. Target heading = IMU yaw + pan angle.

## Checklist

### Phase 0: Setup
- [x] Create the app in App Lab
- [x] Create the repo and add it as a submodule
- [x] Check board resources (3.6 GB RAM, 4 cores, 14 GB disk free)

### Phase 1: LLM
- [ ] Add the LLM Brick; download Qwen3.5-0.8B
- [ ] Hello test: one `chat()` call, log the reply and time
- [ ] Stub skills that only log their calls
- [ ] System prompt: Dug persona, rules, `cannot_do`
- [ ] `tests/commands.json`: ~20 commands (easy, multi-step, impossible)
- [ ] Run on Qwen3.5-0.8B: accuracy, seconds per command, RAM
- [ ] Rerun on Gemma 3 1B
- [ ] Pick the model

**Pass:** most commands right (target set after the first run), acceptable speed, no crash on impossible requests.

### Phase 2: Basic skills
- [ ] MQTT: cmd topic, reply topic, `/status`
- [ ] `mqtt_reply`, `cannot_do`
- [ ] `led_text` (sketch + Bridge)
- [ ] `get_yaw` (reuse step-counter IMU code)
- [ ] `drive`, `turn`, `stop` (reuse door-to-door-service / sumo-wrestler motor code)
- [ ] Safety: motors stop on shutdown; validate calls before running
- [ ] Swap stubs for real skills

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
- [ ] WebUI dashboard: camera feed with boxes, command, LLM plan, yaw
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
