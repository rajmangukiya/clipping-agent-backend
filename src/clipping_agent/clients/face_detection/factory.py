from functools import lru_cache

from clipping_agent.clients.face_detection.base import FaceDetector
from clipping_agent.clients.face_detection.yunet_face_detector import YuNetFaceDetector
from clipping_agent.config import get_settings


@lru_cache
def get_face_detector() -> FaceDetector | None:
    """None when CLIP_REFRAME=centre."""
    settings = get_settings()
    if settings.clip_reframe == "centre":
        return None
    # the stricter FACE_MIN_SCORE is applied per person by the clips feature
    return YuNetFaceDetector(
        model_path=settings.face_model_path,
        score_threshold=min(settings.face_track_score, settings.face_min_score),
    )
