from abc import ABC, abstractmethod

import numpy as np

from clipping_agent.clients.face_detection.schemas import FaceBox


class FaceDetector(ABC):
    """Finds faces in single images. Raises FaceDetectionError on failure."""

    @abstractmethod
    def detect(self, image: np.ndarray) -> list[FaceBox]:
        """Faces in a BGR uint8 image (height x width x 3), in that image's pixels."""
