import cv2
import numpy as np
from pathlib import Path

from gpis.segmentation import draw_boundaries, segment_at, segment_image

SAMPLES = Path(__file__).resolve().parent.parent / "gpis" / "static" / "samples"


def load(name):
    return cv2.imread(str(SAMPLES / name))


def test_landscape_has_distinct_objects():
    r = segment_image(load("landscape.png"))
    assert r.labels.shape == r.image.shape[:2]
    assert r.n_segments >= 6
    sun, lake, roof = segment_at(r.labels, 520, 80), segment_at(r.labels, 450, 340), segment_at(r.labels, 125, 230)
    assert len({sun, lake, roof}) == 3


def test_clicks_anywhere_in_a_region_match():
    r = segment_image(load("landscape.png"))
    assert segment_at(r.labels, 520, 80) == segment_at(r.labels, 500, 100)  # two points on the sun


def test_shapes_background_plus_five():
    assert segment_image(load("shapes.png")).n_segments == 6


def test_deterministic():
    a = segment_image(load("landscape.png")).labels
    b = segment_image(load("landscape.png")).labels
    assert np.array_equal(a, b)


def test_resizes_large_images():
    big = cv2.resize(load("landscape.png"), (1920, 1260))
    assert segment_image(big).image.shape[1] == 640


def test_boundaries_overlay_shape():
    r = segment_image(load("shapes.png"))
    assert draw_boundaries(r.image, r.labels).shape == r.image.shape
