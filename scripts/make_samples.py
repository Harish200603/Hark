"""Generate the bundled sample images (no copyright issues, fully reproducible)."""
from pathlib import Path

import cv2
import numpy as np

OUT = Path(__file__).resolve().parent.parent / "gpis" / "static" / "samples"


def landscape():
    h, w = 420, 640
    img = np.zeros((h, w, 3), np.uint8)
    for y in range(260):  # sky gradient
        t = y / 260
        img[y] = (int(235 - 60 * t), int(200 - 30 * t), int(140 - 40 * t))
    cv2.circle(img, (520, 80), 45, (60, 200, 255), -1)                         # sun
    cv2.fillPoly(img, [np.array([[0, 260], [150, 120], [300, 260]])], (90, 110, 120))   # mountain
    cv2.fillPoly(img, [np.array([[200, 260], [380, 90], [560, 260]])], (110, 125, 140))
    img[260:] = (60, 150, 70)                                                    # grass
    cv2.ellipse(img, (450, 340), (150, 45), 0, 0, 360, (180, 120, 40), -1)       # lake
    cv2.rectangle(img, (70, 250), (180, 340), (40, 60, 170), -1)                 # house
    cv2.fillPoly(img, [np.array([[60, 250], [125, 195], [190, 250]])], (30, 30, 110))   # roof
    cv2.rectangle(img, (112, 295), (138, 340), (20, 50, 90), -1)                 # door
    cv2.rectangle(img, (240, 300), (256, 370), (30, 60, 90), -1)                 # tree trunk
    cv2.circle(img, (248, 285), 35, (30, 100, 30), -1)                           # tree top
    return img


def shapes():
    h, w = 420, 640
    img = np.full((h, w, 3), (235, 235, 240), np.uint8)
    cv2.rectangle(img, (40, 40), (220, 180), (200, 90, 40), -1)
    cv2.circle(img, (420, 120), 80, (40, 160, 230), -1)
    cv2.fillPoly(img, [np.array([[80, 380], [200, 230], [320, 380]])], (60, 180, 60))
    cv2.ellipse(img, (500, 320), (100, 60), 20, 0, 360, (150, 60, 170), -1)
    cv2.rectangle(img, (340, 250), (400, 400), (40, 40, 200), -1)
    return img


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(OUT / "landscape.png"), landscape())
    cv2.imwrite(str(OUT / "shapes.png"), shapes())
    print("wrote samples to", OUT)
