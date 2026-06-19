from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import cv2
import cv2.data


@dataclass
class CameraPresence:
    present: bool
    mood_hint: str
    details: Optional[str] = None


class CameraAnalyzer:
    def __init__(self, device_index: int, min_face_size: int, smile_threshold: float) -> None:
        self.device_index = device_index
        self.min_face_size = min_face_size
        self.smile_threshold = smile_threshold
        self.face_cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        )
        self.smile_cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + "haarcascade_smile.xml"
        )

    def analyze(self) -> CameraPresence:
        cap = cv2.VideoCapture(self.device_index)
        try:
            ok, frame = cap.read()
            if not ok or frame is None:
                return CameraPresence(False, "unknown", "No camera frame available.")

            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = self.face_cascade.detectMultiScale(
                gray, scaleFactor=1.1, minNeighbors=5, minSize=(self.min_face_size, self.min_face_size)
            )
            if len(faces) == 0:
                return CameraPresence(False, "unknown", "No face detected.")

            # Coarse mood hint: check for smiles inside the largest face.
            largest = max(faces, key=lambda f: f[2] * f[3])
            (x, y, w, h) = largest
            roi_gray = gray[y : y + h, x : x + w]
            smiles = self.smile_cascade.detectMultiScale(
                roi_gray, scaleFactor=1.7, minNeighbors=20
            )
            mood = "neutral"
            if len(smiles) > 0:
                mood = "positive"

            return CameraPresence(True, mood, f"faces={len(faces)} smiles={len(smiles)}")
        finally:
            cap.release()
