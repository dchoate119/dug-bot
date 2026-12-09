"""How much of a person's torso is a named color."""

import cv2
import numpy as np

# OpenCV HSV: hue 0-179. Each entry: list of (low, high) HSV bounds; a pixel matches any of them.
COLORS = {
    "red":    [((0, 80, 50), (9, 255, 255)), ((170, 80, 50), (179, 255, 255))],
    "orange": [((10, 80, 50), (21, 255, 255))],
    "yellow": [((22, 80, 50), (34, 255, 255))],
    "green":  [((35, 60, 40), (85, 255, 255))],
    "blue":   [((90, 60, 40), (130, 255, 255))],
    "purple": [((131, 50, 40), (160, 255, 255))],
    "pink":   [((161, 40, 80), (169, 255, 255))],
    "black":  [((0, 0, 0), (179, 255, 55))],
    "white":  [((0, 0, 180), (179, 40, 255))],
    "gray":   [((0, 0, 56), (179, 40, 179))],
}


def parse(text):
    """First known color word in text ("blue sweatshirt" -> "blue"), else None."""
    for word in str(text).lower().replace("grey", "gray").split():
        if word.strip(".,!?\"'") in COLORS:
            return word.strip(".,!?\"'")
    return None


def decode(jpeg):
    return cv2.imdecode(np.frombuffer(jpeg, np.uint8), cv2.IMREAD_COLOR)


def torso_score(img, box, name, box_w=640, box_h=480):
    """Fraction of torso pixels (middle half across, 15-50% down the box) that are the color.
    box is in box_w x box_h camera pixels; img may be a different size."""
    sx, sy = img.shape[1] / box_w, img.shape[0] / box_h
    x1, y1, x2, y2 = box
    w, h = x2 - x1, y2 - y1
    cx1, cx2 = int((x1 + 0.25 * w) * sx), int((x2 - 0.25 * w) * sx)
    cy1, cy2 = int((y1 + 0.15 * h) * sy), int((y1 + 0.5 * h) * sy)
    crop = img[max(0, cy1):cy2, max(0, cx1):cx2]
    if crop.size == 0:
        return 0.0
    hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
    mask = np.zeros(hsv.shape[:2], np.uint8)
    for lo, hi in COLORS[name]:
        mask |= cv2.inRange(hsv, np.array(lo), np.array(hi))
    return float(np.count_nonzero(mask)) / mask.size
