"""Image segmentation for the graphical password.

The uploaded image is split into a small number of meaningful regions
(segments). A password is an ordered sequence of segment IDs, so a click
anywhere inside the right region counts. That gives the user a natural
"tolerance" without storing raw click coordinates.

Pipeline
--------
1. Resize to a fixed width so every image behaves the same.
2. Mean-shift filtering to flatten texture while keeping edges.
3. K-means colour clustering in the CIE Lab colour space.
4. Connected components, so two separate blobs of one colour become two segments.
5. Merge segments smaller than ``min_area_ratio`` into their nearest neighbour.
6. Relabel segments 0..N-1 in reading order (top-left first).
"""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np
from scipy import ndimage

TARGET_WIDTH = 640


@dataclass
class SegmentationResult:
    image: np.ndarray      # resized BGR image
    labels: np.ndarray     # int32 label map, same height/width as image
    n_segments: int


def resize_to_width(image: np.ndarray, width: int = TARGET_WIDTH) -> np.ndarray:
    h, w = image.shape[:2]
    if w == width:
        return image
    scale = width / float(w)
    interp = cv2.INTER_AREA if scale < 1 else cv2.INTER_CUBIC
    return cv2.resize(image, (width, int(round(h * scale))), interpolation=interp)


def _kmeans_labels(image: np.ndarray, k: int, seed: int = 42) -> np.ndarray:
    lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)
    data = lab.reshape(-1, 3).astype(np.float32)
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0)
    cv2.setRNGSeed(seed)
    _, labels, _ = cv2.kmeans(data, k, None, criteria, 3, cv2.KMEANS_PP_CENTERS)
    return labels.reshape(image.shape[:2])


def _split_connected(cluster_map: np.ndarray) -> np.ndarray:
    """Give every connected blob of every colour cluster its own label."""
    out = np.zeros(cluster_map.shape, dtype=np.int32)
    next_label = 1
    for c in np.unique(cluster_map):
        n, comp = cv2.connectedComponents((cluster_map == c).astype(np.uint8), connectivity=4)
        for i in range(1, n):
            out[comp == i] = next_label
            next_label += 1
    return out


def _is_thin(mask: np.ndarray, min_thickness: int) -> bool:
    """True when a region is a thin sliver (e.g. anti-aliased edge pixels)."""
    kernel = np.ones((min_thickness, min_thickness), np.uint8)
    return not cv2.erode(mask.astype(np.uint8), kernel).any()


def _merge_small(labels: np.ndarray, min_area: int, min_thickness: int = 9) -> np.ndarray:
    """Hand every pixel of a too-small or too-thin segment to the nearest kept segment."""
    ids, counts = np.unique(labels, return_counts=True)
    small = np.array([i for i, c in zip(ids, counts)
                      if c < min_area or _is_thin(labels == i, min_thickness)], dtype=ids.dtype)
    if len(small) == 0:
        return labels
    if len(small) == len(ids):  # everything is small: keep the largest
        small = ids[ids != ids[np.argmax(counts)]]
    mask_small = np.isin(labels, small)
    # For each small pixel, find the index of the nearest "kept" pixel.
    _, (iy, ix) = ndimage.distance_transform_edt(mask_small, return_indices=True)
    merged = labels.copy()
    merged[mask_small] = labels[iy[mask_small], ix[mask_small]]
    return merged


def _relabel_reading_order(labels: np.ndarray) -> tuple[np.ndarray, int]:
    ids = np.unique(labels)
    centroids = ndimage.center_of_mass(np.ones_like(labels), labels, ids)
    # Sort by row band (64 px) then by column, like reading a page.
    order = sorted(range(len(ids)), key=lambda i: (int(centroids[i][0] // 64), centroids[i][1]))
    lut = np.zeros(labels.max() + 1, dtype=np.int32)
    for new, i in enumerate(order):
        lut[ids[i]] = new
    return lut[labels], len(ids)


def segment_image(image: np.ndarray, k: int = 10, min_area_ratio: float = 0.004) -> SegmentationResult:
    """Segment a BGR image into clickable regions."""
    if image is None or image.ndim != 3:
        raise ValueError("Expected a colour (BGR) image")
    img = resize_to_width(image)
    smooth = cv2.pyrMeanShiftFiltering(img, sp=7, sr=25)
    clusters = _kmeans_labels(smooth, k)
    labels = _split_connected(clusters)
    min_area = max(1, int(min_area_ratio * labels.size))
    labels = _merge_small(labels, min_area)
    labels, n = _relabel_reading_order(labels)
    return SegmentationResult(image=img, labels=labels, n_segments=n)


def segment_at(labels: np.ndarray, x: float, y: float) -> int:
    """Return the segment ID under a click (x, y in resized-image pixels)."""
    h, w = labels.shape
    xi = int(np.clip(round(x), 0, w - 1))
    yi = int(np.clip(round(y), 0, h - 1))
    return int(labels[yi, xi])


def draw_boundaries(image: np.ndarray, labels: np.ndarray, color=(255, 255, 255)) -> np.ndarray:
    """Overlay segment boundaries so the user can see the regions."""
    edges = np.zeros(labels.shape, dtype=bool)
    edges[:, 1:] |= labels[:, 1:] != labels[:, :-1]
    edges[1:, :] |= labels[1:, :] != labels[:-1, :]
    edges = cv2.dilate(edges.astype(np.uint8), np.ones((2, 2), np.uint8)).astype(bool)
    out = image.copy()
    out[edges] = color
    return out
