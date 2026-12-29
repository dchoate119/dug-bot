# Dug-Bot

An **on-board** LLM-powered tracker robot inspired by Dug from *Up*. It takes plain-English
commands over MQTT ("follow the person in the red sweatshirt"), runs them
through an LLM on the Arduino UNO Q, does the task and reports back.


## Demo

**Full demo** (4x speed)

![Full demo](docs/demo_full.gif)

**Following outdoors** (2x speed)

https://github.com/user-attachments/assets/c1621c3f-62fc-41cc-a46a-b4c8adbd015a

## How it works

**NOTE: Parts of CAD design and code created using Generative AI (claude + claude clode)**

```mermaid
flowchart LR
    U["You<br/>MQTT or web page"] -->|command| L
    subgraph Q["Arduino UNO Q"]
        L["LLM<br/>writes a plan"] -->|skill calls| S["Skills<br/>drive, turn, LED"]
        S -->|follow_me| F["Follow loop<br/>10 Hz"]
        D["Person detector<br/>+ shirt color"] --> F
        S --> M["Microcontroller<br/>motors, servo, IMU"]
        F --> M
    end
    C["Webcam"] --> D
    S -->|reply| U
```

The LLM turns a command into skill calls, one per line. For example, "Turn left
90 degrees and report your heading" becomes:

```
turn_left(90)
report_heading()
```

- **Safety**: only known skills run; the LLM's text is never executed as code. "Stop" skips the LLM.
- **Following** doesn't use the LLM. The detector finds the person 1–2 times a second, and a 10 Hz loop uses the IMU to keep the camera on them while the body turns and drives.
- **MQTT**: `test.mosquitto.org`, commands on `ME193/q/daniel/cmd`, replies on `ME193/q/daniel/reply`.

## Hardware

![Dug and the CAD model](docs/dug_joint.png)

| CAD | Built |
| --- | --- |
| <img src="docs/no_case2.png" height="350"> | <img src="docs/real.jpg" height="350"> |

| Part | Pins |
| --- | --- |
| Arduino UNO Q | |
| 2 drive motors + motor driver | D5/D6 (left), D3/D10 (right) |
| MG995 servo, pans the camera | D9 |
| MPU-6050 IMU | SDA D20, SCL D21 |
| USB webcam | |

## LLM

**Qwen3.5-0.8B** (507 MB, ~0.5 GB of RAM) runs on the board through Arduino's
LLM Brick (llama.cpp). We also tested Gemma 3 1B, but it made unsafe mistakes.

## Skills

| Skill | What it does |
| --- | --- |
| `follow_me(color)` | Follow a person, optionally by shirt color |
| `drive(speed, seconds)` | Drive forward or back, 5 s max |
| `turn_left(degrees)` / `turn_right(degrees)` | Turn in place using IMU yaw |
| `stop()` | Stop all motion |
| `led_text(text)` | Scroll text on the LED matrix |
| `mqtt_reply(message)` | Send a message back |
| `report_heading()` | Send the current IMU heading back |
| `cannot_do(reason)` | Explain why a request can't be done |

## Run it

1. Copy this repo to `/home/arduino/ArduinoApps/dug-bot` on the UNO Q and start it from Arduino App Lab.
2. Wait about 50 s for the LLM to warm up.
3. Open `http://<board-ip>:7000` to chat with Dug and see its camera and heading.

## Code breakdown

```
python/
  main.py         entry point: camera, detector, web page, command loop
  mqtt_link.py    MQTT connection: queues commands, publishes replies
  brain.py        LLM setup, system prompt, reads and runs the plan
  skills.py       skills the LLM can call
  follow.py       follow controller: camera pan, steering, lost-target search
  color.py        shirt color check
  hw.py           calls to the sketch, motor trim
sketch/           motors, servo, IMU, LED matrix
assets/           web page
tests/            test commands with the expected skill calls
msc/              CAD
```
