from __future__ import annotations

import threading
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np


@dataclass(frozen=True)
class MatchResult:
    found: bool
    score: float
    x: int
    y: int
    width: int
    height: int


@dataclass(frozen=True)
class OcrWord:
    text: str
    confidence: float
    x: int
    y: int
    box: list[list[int]]


_ocr_engine = None
_ocr_lock = threading.Lock()


def decode_image(image: bytes | np.ndarray) -> np.ndarray:
    if isinstance(image, np.ndarray):
        return image
    decoded = cv2.imdecode(np.frombuffer(image, dtype=np.uint8), cv2.IMREAD_COLOR)
    if decoded is None:
        raise ValueError("invalid image bytes")
    return decoded


def match_template(image: bytes | np.ndarray, template_path: str | Path, threshold: float = 0.85, region: tuple[int, int, int, int] | None = None) -> MatchResult:
    if not 0 <= threshold <= 1:
        raise ValueError("threshold must be between 0 and 1")
    source = decode_image(image)
    template = cv2.imread(str(template_path), cv2.IMREAD_COLOR)
    if template is None:
        raise FileNotFoundError(template_path)
    offset_x = offset_y = 0
    if region is not None:
        x, y, width, height = region
        if width <= 0 or height <= 0 or x < 0 or y < 0 or x + width > source.shape[1] or y + height > source.shape[0]:
            raise ValueError("region is outside the screenshot")
        source = source[y:y + height, x:x + width]
        offset_x, offset_y = x, y
    if template.shape[0] > source.shape[0] or template.shape[1] > source.shape[1]:
        raise ValueError("template is larger than the search region")
    result = cv2.matchTemplate(source, template, cv2.TM_CCOEFF_NORMED)
    _, score, _, location = cv2.minMaxLoc(result)
    x, y = location
    height, width = template.shape[:2]
    found = score >= threshold
    center_x = offset_x + x + width // 2
    center_y = offset_y + y + height // 2
    return MatchResult(found, float(score), center_x, center_y, width, height)


def _get_ocr_engine():
    global _ocr_engine
    with _ocr_lock:
        if _ocr_engine is None:
            try:
                from rapidocr_onnxruntime import RapidOCR
            except ImportError as exc:
                raise RuntimeError("rapidocr-onnxruntime is not installed") from exc
            _ocr_engine = RapidOCR()
        return _ocr_engine


def ocr_image(image: bytes | np.ndarray) -> list[OcrWord]:
    source = decode_image(image)
    result, _ = _get_ocr_engine()(source)
    words: list[OcrWord] = []
    for item in result or []:
        if len(item) < 3:
            continue
        box, text, score = item
        points = [[int(round(point[0])), int(round(point[1]))] for point in box]
        words.append(OcrWord(str(text), float(score), int(round(sum(p[0] for p in points) / 4)), int(round(sum(p[1] for p in points) / 4)), points))
    return words
