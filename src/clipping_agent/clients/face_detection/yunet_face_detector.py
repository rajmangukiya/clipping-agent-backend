import hashlib
import logging
import threading
import urllib.request
from pathlib import Path

import numpy as np
import onnxruntime as ort

from clipping_agent.clients.face_detection.base import FaceDetector
from clipping_agent.clients.face_detection.exceptions import FaceDetectionError
from clipping_agent.clients.face_detection.schemas import FaceBox

logger = logging.getLogger(__name__)

MODEL_URL = (
    "https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx"
)
MODEL_SHA256 = "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4"
DEFAULT_MODEL_PATH = Path.home() / ".cache" / "clipping-agent" / "face_detection_yunet_2023mar.onnx"
_DOWNLOAD_TIMEOUT_SECONDS = 60
_INPUT_SIZE = 640  # the model's fixed input: 640 x 640
_STRIDES = (8, 16, 32)


class YuNetFaceDetector(FaceDetector):
    """YuNet (OpenCV's ~230 KB face CNN) run with onnxruntime on the CPU. The model is fetched on first use.

    onnxruntime instead of OpenCV: OpenCV bundles its own FFmpeg libraries, which clash with PyAV's
    (used by faster-whisper) when both load in one process on macOS.
    """

    def __init__(
        self,
        model_path: Path | None = None,
        score_threshold: float = 0.8,
        nms_threshold: float = 0.3,
        max_faces: int = 20,
    ) -> None:
        self._model_path = model_path or DEFAULT_MODEL_PATH
        self._score_threshold = score_threshold
        self._nms_threshold = nms_threshold
        self._max_faces = max_faces
        self._session: ort.InferenceSession | None = None
        self._load_lock = threading.Lock()

    def detect(self, image: np.ndarray) -> list[FaceBox]:
        if image.ndim != 3 or image.shape[2] != 3:
            raise FaceDetectionError(f"Expected a BGR image (height x width x 3), got shape {image.shape}")
        session = self._load()
        blob, scale = _letterbox(image)
        try:
            names = [o.name for o in session.get_outputs()]
            outputs = dict(zip(names, session.run(names, {session.get_inputs()[0].name: blob})))
        except Exception as e:  # onnxruntime raises its own untyped errors
            raise FaceDetectionError(f"YuNet failed on a {image.shape[1]}x{image.shape[0]} image: {e}") from e

        boxes, scores, landmarks = _decode(outputs, self._score_threshold)
        keep = _nms(boxes, scores, self._nms_threshold)[: self._max_faces]
        return [
            FaceBox(
                x=float(boxes[i, 0]),
                y=float(boxes[i, 1]),
                width=float(boxes[i, 2]),
                height=float(boxes[i, 3]),
                score=float(scores[i]),
                landmarks=tuple((float(landmarks[i, 2 * k]), float(landmarks[i, 2 * k + 1])) for k in range(5)),
            ).scaled(1 / scale)
            for i in keep
        ]

    def _load(self) -> ort.InferenceSession:
        # onnxruntime sessions are safe to run from several threads; only creating one needs the lock
        with self._load_lock:
            if self._session is None:
                if not self._model_path.is_file():
                    self._download()
                options = ort.SessionOptions()
                options.log_severity_level = 3  # errors only
                try:
                    self._session = ort.InferenceSession(
                        str(self._model_path), options, providers=["CPUExecutionProvider"]
                    )
                except Exception as e:
                    raise FaceDetectionError(f"Cannot load the face model {self._model_path}: {e}") from e
            return self._session

    def _download(self) -> None:
        logger.info("Downloading the face detection model to %s", self._model_path)
        partial = self._model_path.with_suffix(".part")
        try:
            self._model_path.parent.mkdir(parents=True, exist_ok=True)
            with urllib.request.urlopen(MODEL_URL, timeout=_DOWNLOAD_TIMEOUT_SECONDS) as response:
                data = response.read()
            if hashlib.sha256(data).hexdigest() != MODEL_SHA256:
                raise FaceDetectionError(f"Downloaded face model does not match its checksum ({MODEL_URL})")
            partial.write_bytes(data)
            partial.replace(self._model_path)  # never leave a half-written model behind
        except OSError as e:
            raise FaceDetectionError(
                f"Cannot download the face model from {MODEL_URL}: {e}. Download it manually and set FACE_MODEL_PATH"
            ) from e


def _letterbox(image: np.ndarray) -> tuple[np.ndarray, float]:
    """Shrink to fit 640 x 640 if needed, pad the rest with black; returns the NCHW float blob and the scale."""
    height, width = image.shape[:2]
    scale = min(1.0, _INPUT_SIZE / max(height, width))
    if scale < 1.0:
        rows = (np.arange(round(height * scale)) / scale).astype(int)
        cols = (np.arange(round(width * scale)) / scale).astype(int)
        image = image[rows][:, cols]
    padded = np.zeros((_INPUT_SIZE, _INPUT_SIZE, 3), dtype=np.float32)
    padded[: image.shape[0], : image.shape[1]] = image
    return padded.transpose(2, 0, 1)[np.newaxis], scale


def _decode(
    outputs: dict[str, np.ndarray], score_threshold: float
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """YuNet's anchor-free heads -> boxes (x, y, w, h), scores and 5 landmarks (x, y pairs), in input pixels."""
    all_boxes, all_scores, all_landmarks = [], [], []
    for stride in _STRIDES:
        cls = outputs[f"cls_{stride}"][0, :, 0]
        obj = outputs[f"obj_{stride}"][0, :, 0]
        bbox = outputs[f"bbox_{stride}"][0]
        kps = outputs[f"kps_{stride}"][0]
        scores = np.sqrt(np.clip(cls, 0, 1) * np.clip(obj, 0, 1))
        index = np.nonzero(scores >= score_threshold)[0]
        cols = _INPUT_SIZE // stride
        row, col = index // cols, index % cols
        b = bbox[index]
        centre_x = (col + b[:, 0]) * stride
        centre_y = (row + b[:, 1]) * stride
        w = np.exp(b[:, 2]) * stride
        h = np.exp(b[:, 3]) * stride
        all_boxes.append(np.stack([centre_x - w / 2, centre_y - h / 2, w, h], axis=1))
        all_scores.append(scores[index])
        points = kps[index].copy()
        points[:, 0::2] = (points[:, 0::2] + col[:, None]) * stride
        points[:, 1::2] = (points[:, 1::2] + row[:, None]) * stride
        all_landmarks.append(points)
    return np.concatenate(all_boxes), np.concatenate(all_scores), np.concatenate(all_landmarks)


def _nms(boxes: np.ndarray, scores: np.ndarray, threshold: float) -> list[int]:
    """Indices of the best boxes, dropping any that overlap a better one by more than `threshold` (IoU)."""
    order = list(np.argsort(-scores))
    x1, y1 = boxes[:, 0], boxes[:, 1]
    x2, y2 = x1 + boxes[:, 2], y1 + boxes[:, 3]
    areas = boxes[:, 2] * boxes[:, 3]
    keep = []
    while order:
        best, rest = order[0], np.array(order[1:], dtype=int)
        keep.append(int(best))
        if rest.size == 0:
            break
        overlap_w = np.clip(np.minimum(x2[best], x2[rest]) - np.maximum(x1[best], x1[rest]), 0, None)
        overlap_h = np.clip(np.minimum(y2[best], y2[rest]) - np.maximum(y1[best], y1[rest]), 0, None)
        overlap = overlap_w * overlap_h
        iou = overlap / (areas[best] + areas[rest] - overlap)
        order = list(rest[iou <= threshold])
    return keep
