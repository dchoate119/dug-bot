"""Follow a person with a panning camera.

Vision (1-2 Hz) only updates target_heading: where the person is, as an IMU yaw.
A 10 Hz loop then points the camera at target_heading and steers the body toward it,
so the camera stays on the person while the body turns. Angles: left is +, like yaw.
"""

import threading
import time

import color
import mqtt_link
from hw import call

FRAME_W = 640
CAM_HFOV_DEG = 60     # camera's horizontal view angle (guess)
SERVO_FORWARD = 90    # servo angle with the camera facing forward; set after remount
SERVO_MIN, SERVO_MAX = 0, 180  # 0 = right 90 deg, 180 = left 90 deg

TARGET_W = 450        # stop when the box is this wide (height maxes out at 480 too early up close)
DEADBAND_DEG = 5      # body counts as facing the person within this
TURN_GAIN = 3         # wheel PWM per degree of heading error
MIN_TURN_PWM = 110    # below this the wheels don't move
MAX_TURN_PWM = 150
FWD_PWM = 140
FWD_MAX_ERR_DEG = 25  # only drive forward when roughly facing the person
LOST_S = 2.0          # no person for this long: search
SEARCH_STEP_DEG = 20
SEARCH_SETTLE_S = 0.3  # let the servo get there before looking
SEARCH_DWELL_S = 0.7   # wait this long at each step for a detection
SPIN_PWM = 150
PERIOD_S = 0.1
MIN_SCORE = 0.25      # torso at least this fraction of the color counts as a match
SWITCH_MISSES = 3     # locked person fails color this many times while someone else matches: switch

_lock = threading.Lock()
_people = []          # latest people as (box, color score); box is (x1, y1, x2, y2)
_seen_at = 0.0        # time of the latest detection with a person
_match_at = 0.0       # time of the latest detection with a person of the right color
_running = False
_color = None         # color name to follow, or None for anyone
_relock = False       # set by start() to pick the target again


def update(detections, frame=None):
    """Called on every detector callback. Returns each person's color score (None when no color)."""
    global _people, _seen_at, _match_at
    boxes = [tuple(p["bounding_box_xyxy"]) for p in detections.get("person", [])]
    if not boxes:
        return []
    name = _color
    if name:
        img = color.decode(frame) if frame else None
        if img is None:
            print("FOLLOW no frame for color check")
            scores = [0.0] * len(boxes)
        else:
            scores = [color.torso_score(img, b, name) for b in boxes]
    else:
        scores = [1.0] * len(boxes)
    now = time.monotonic()
    with _lock:
        _people, _seen_at = list(zip(boxes, scores)), now
        if max(scores) >= MIN_SCORE:
            _match_at = now
    return scores if name else None


def _say(text):
    """Progress update: page chat and MQTT reply."""
    print(f"FOLLOW say {text!r}")
    mqtt_link.publish(text)


def _who():
    return f"the {_color} shirt" if _color else "you"


def _size(b):
    return (b[2] - b[0]) * (b[3] - b[1])


def _nearest(people, last):
    """Person whose box is most like the last target's (center x and width)."""
    lx, lw = (last[0] + last[2]) / 2, last[2] - last[0]
    return min(people, key=lambda p: abs((p[0][0] + p[0][2]) / 2 - lx) + abs((p[0][2] - p[0][0]) - lw))


def _clamp(x, lo, hi):
    return max(lo, min(hi, x))


def _found_since(t0, wait):
    """Wait up to `wait` s for a person detected after t0."""
    end = time.monotonic() + wait
    while _running and time.monotonic() < end:
        with _lock:
            if _match_at > t0:
                return True
        time.sleep(0.05)
    return False


def _sweep(pan, side):
    """Pan the camera to the `side` end (+1 left, -1 right), then the other end.
    Returns the pan where a person was seen, or None."""
    first = list(range(pan, SERVO_MAX + 1, SEARCH_STEP_DEG)) if side > 0 else list(range(pan, SERVO_MIN - 1, -SEARCH_STEP_DEG))
    second = list(range(pan - SEARCH_STEP_DEG, SERVO_MIN - 1, -SEARCH_STEP_DEG)) if side > 0 else list(range(pan + SEARCH_STEP_DEG, SERVO_MAX + 1, SEARCH_STEP_DEG))
    for angle in first + second:
        if not _running:
            return None
        call("servo", angle)
        time.sleep(SEARCH_SETTLE_S)
        if _found_since(time.monotonic(), SEARCH_DWELL_S):
            print(f"FOLLOW search found at pan={angle}")
            return angle
    return None


def _spin_180():
    """Spin in place 180 deg using the IMU (same idea as skills._turn)."""
    start = call("yaw")
    end = time.monotonic() + 6
    while _running and abs(call("yaw") - start) < 180 and time.monotonic() < end:
        call("drive", -SPIN_PWM, SPIN_PWM)
        time.sleep(0.02)
    call("drive", 0, 0)
    time.sleep(0.3)


def _search(pan, side):
    """Look for the person: camera sweep, then turn around and sweep again."""
    print(f"FOLLOW search, last seen {'left' if side > 0 else 'right'}")
    _say(f"Lost {_who()}, looking around...")
    call("drive", 0, 0)
    found = _sweep(pan, side)
    if found is None and _running:
        print("FOLLOW search: turning around")
        _say("Not on this side, turning around...")
        _spin_180()
        found = _sweep(SERVO_FORWARD, side)
    return found


def _pick(people, last, misses):
    """Choose the target. Returns (box or None, misses)."""
    matching = [p for p in people if p[1] >= MIN_SCORE]
    if last is None:  # not locked: best color match (or biggest when following anyone)
        if not matching:
            return None, 0
        return max(matching, key=lambda p: (p[1], _size(p[0])))[0], 0
    box, score = _nearest(people, last)
    others = [p for p in matching if p[0] != box]
    if score < MIN_SCORE and others:
        misses += 1
        if misses >= SWITCH_MISSES:
            print("FOLLOW switching to a better color match")
            _say(f"Switching to a better {_color} match.")
            return max(others, key=lambda p: p[1])[0], 0
        return box, misses
    return box, 0


def _loop():
    global _running, _relock
    pan = SERVO_FORWARD
    call("servo", pan)
    target = None         # person's heading as a yaw, None until the first detection
    last = None           # locked target's box
    misses = 0
    close = False
    used_at = time.monotonic()
    target_at = used_at   # when the target was last seen
    while _running:
        now = time.monotonic()
        if _relock:
            _relock, last, misses = False, None, 0
        with _lock:
            people, seen_at = _people, _seen_at
        if now - target_at > LOST_S:
            side = 1 if target is None or target - call("yaw") >= 0 else -1
            found = _search(pan, side)
            if found is None:
                print("FOLLOW lost")
                if _running:
                    _say(f"I couldn't find {_who()}. Stopping.")
                break
            pan, last, misses = found, None, 0  # re-pick by color from this camera angle
            target_at = time.monotonic()
            continue
        yaw = call("yaw")

        if seen_at > used_at:  # new detection: re-aim
            used_at = seen_at
            box, misses = _pick(people, last, misses)
            if box is None:
                time.sleep(PERIOD_S)
                continue
            if last is None:
                _say(f"Found {_who()}! Following.")
            last, target_at = box, now
            x1, y1, x2, y2 = box
            score = dict(people)[box]
            bearing = -((x1 + x2) / 2 - FRAME_W / 2) / FRAME_W * CAM_HFOV_DEG  # + = left of image center
            target = yaw + (pan - SERVO_FORWARD) + bearing
            w, h = x2 - x1, y2 - y1
            close = w >= TARGET_W
            print(f"FOLLOW bearing={bearing:+.0f} target={target:.0f} yaw={yaw:.0f} w={w:.0f} h={h:.0f}"
                  + (f" {_color}={score:.2f}" if _color else "") + (" close" if close else ""))

        if target is None:
            call("drive", 0, 0)
            time.sleep(PERIOD_S)
            continue

        err = target - yaw  # person's direction relative to the body, + = left

        # Camera: point at the person, counter-rotating as the body turns
        new_pan = round(_clamp(SERVO_FORWARD + err, SERVO_MIN, SERVO_MAX))
        if abs(new_pan - pan) >= 2:
            pan = new_pan
            call("servo", pan)

        # Body: turn toward the person, and drive forward when roughly facing them
        fwd = FWD_PWM if not close and abs(err) < FWD_MAX_ERR_DEG else 0
        turn = 0
        if abs(err) > DEADBAND_DEG:
            low = 0 if fwd else MIN_TURN_PWM  # spinning in place needs the minimum; curving doesn't
            turn = _clamp(TURN_GAIN * abs(err), low, MAX_TURN_PWM) * (1 if err > 0 else -1)
        call("drive", int(_clamp(fwd - turn, -255, 255)), int(_clamp(fwd + turn, -255, 255)))  # left turn: right wheel faster

        time.sleep(PERIOD_S)
    _running = False
    call("drive", 0, 0)
    call("servo", SERVO_FORWARD)


def start(color_name=None):
    """Follow anyone, or the person wearing color_name."""
    global _running, _color, _relock
    _color = color_name
    print(f"FOLLOW start color={color_name}")
    if _running:
        _relock = True  # already following: pick again with the new color
        return
    _running = True
    threading.Thread(target=_loop, daemon=True).start()


def stop():
    global _running, _color
    _running, _color = False, None
    call("drive", 0, 0)
    print("FOLLOW stop")
