"""Vision engine: preprocessing + occupancy decision (methodology stages 2 and 4).

Chain: grayscale -> CLAHE (local contrast) -> Gaussian blur -> adaptive
threshold (Gaussian, inverted) -> median blur -> dilate. Each frame becomes a
black-and-white edge map. A slot is Occupied when the
share of white pixels inside its polygon is above a threshold. Cars have many
edges (windows, wheels, panels); empty tarmac has few.
"""
import json

import cv2
import numpy as np


class SlotDetector:
    def __init__(self, slots_path, threshold=0.18, block=25, c=16, clahe=True):
        with open(slots_path) as f:
            cfg = json.load(f)
        self.frame_size = cfg.get("frame_size")  # [w, h] the polygons were drawn on
        self.slots = cfg["slots"]
        self.threshold = threshold  # global default; a slot may carry its own "threshold"
        self.block, self.c = block, c  # adaptive threshold params (block must be odd)
        # CLAHE evens out local contrast first, so car edges survive overcast and
        # evening light, where a fixed adaptive-threshold offset C would miss them.
        self.clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8)) if clahe else None
        self.masks = None
        self._mask_shape = None

    def _scaled_points(self, slot, shape):
        """Scale polygon points if the video is not the size the slots were drawn on."""
        pts = np.array(slot["points"], np.float32)
        if self.frame_size:
            w0, h0 = self.frame_size
            h, w = shape[:2]
            if (w, h) != (w0, h0):
                pts *= (w / w0, h / h0)
        return pts.astype(np.int32)

    def _build_masks(self, shape):
        self.masks = []
        for s in self.slots:
            m = np.zeros(shape[:2], np.uint8)
            cv2.fillPoly(m, [self._scaled_points(s, shape)], 255)
            self.masks.append((m, max(cv2.countNonZero(m), 1)))
        self._mask_shape = shape[:2]

    def preprocess(self, frame):
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        if self.clahe is not None:
            gray = self.clahe.apply(gray)
        blur = cv2.GaussianBlur(gray, (3, 3), 1)
        th = cv2.adaptiveThreshold(blur, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                   cv2.THRESH_BINARY_INV, self.block, self.c)
        th = cv2.medianBlur(th, 5)
        return cv2.dilate(th, np.ones((3, 3), np.uint8), iterations=1)

    def classify(self, frame):
        if self.masks is None or self._mask_shape != frame.shape[:2]:
            self._build_masks(frame.shape)
        binary = self.preprocess(frame)
        result = []
        for s, (mask, area) in zip(self.slots, self.masks):
            white = cv2.countNonZero(cv2.bitwise_and(binary, binary, mask=mask))
            ratio = white / area
            thr = s.get("threshold", self.threshold)
            result.append({"id": s["id"], "ratio": round(ratio, 3),
                           "occupied": ratio > thr})
        return result
