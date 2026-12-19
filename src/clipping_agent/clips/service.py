import logging
import re
import tempfile
import uuid
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

from clipping_agent.clients.llm.base import LLM
from clipping_agent.clients.captions.base import CaptionGenerator
from clipping_agent.clients.captions.schemas import CaptionWord
from clipping_agent.clients.face_detection.base import FaceDetector
from clipping_agent.clients.face_detection.exceptions import FaceDetectionError
from clipping_agent.clients.media.base import VideoProcessor
from clipping_agent.clients.media.exceptions import MediaError
from clipping_agent.clients.media.schemas import Crop, MediaInfo
from clipping_agent.clients.storage.base import Storage, StorageFolder
from clipping_agent.clients.storage.exceptions import StorageError
from clipping_agent.clips.constants import (
    CLIP_END_PADDING_SECONDS,
    CLIP_START_PADDING_SECONDS,
    CLIP_TITLE_MAX_LENGTH,
    MAX_SCORE,
    MIN_SCORE,
    VERTICAL_OUTPUT_HEIGHT,
    VERTICAL_OUTPUT_WIDTH,
    ClipAspect,
    ClipFraming,
    ClipStatus,
)
from clipping_agent.clips.exceptions import ClipNotFound, TranscriptRequired
from clipping_agent.clips.framing import FacePlan, FaceSample, centre_crop, plan_face_crop
from clipping_agent.clips.speakers import mouth_patch
from clipping_agent.clips.models import Clip
from clipping_agent.clips.prompts import SYSTEM_PROMPT, ClipPick, ClipPicks, build_prompt
from clipping_agent.clips.repository import ClipRepository
from clipping_agent.clips.schemas import ClipList, ClipOut
from clipping_agent.transcripts.models import Transcript
from clipping_agent.transcripts.repository import TranscriptRepository
from clipping_agent.videos.exceptions import VideoNotFound
from clipping_agent.videos.repository import VideoRepository

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class ClipRules:
    min_seconds: float
    max_seconds: float
    max_count: int


@dataclass(frozen=True, slots=True)
class FaceTracking:
    detector: FaceDetector
    sample_fps: float
    sample_width: int
    # switch to whoever is talking when people sit too far apart for one window
    follow_speaker: bool = True
    # a person must score this once in a shot to count (the detector itself returns weaker faces too)
    min_score: float = 0.8


@dataclass(frozen=True, slots=True)
class _Span:
    start: float
    end: float
    text: str


class ClipService:
    def __init__(
        self,
        repo: ClipRepository,
        video_repo: VideoRepository,
        transcript_repo: TranscriptRepository,
        llm: LLM,
        rules: ClipRules,
        storage: Storage,
        video_processor: VideoProcessor,
        url_expiry_seconds: int,
        default_aspect: ClipAspect = ClipAspect.VERTICAL,
        caption_generator: CaptionGenerator | None = None,
        face_tracking: FaceTracking | None = None,
    ) -> None:
        self._repo = repo
        self._video_repo = video_repo
        self._transcript_repo = transcript_repo
        self._llm = llm
        self._rules = rules
        self._storage = storage
        self._video_processor = video_processor
        self._url_expiry_seconds = url_expiry_seconds
        self._default_aspect = default_aspect
        self._caption_generator = caption_generator
        self._face_tracking = face_tracking

    def suggest_for_video(self, video_id: uuid.UUID) -> ClipList:
        self._ensure_video(video_id)

        existing = self._repo.list_by_video(video_id)
        if existing:
            return self._to_list(existing)

        transcript = self._transcript_repo.get_by_video(video_id)
        if transcript is None:
            raise TranscriptRequired(video_id)

        segments = transcript.segments
        if not segments or transcript.duration_seconds < self._rules.min_seconds:
            return ClipList(items=[])  # nothing to clip: skip the LLM call

        picks = self._llm.generate(
            system=SYSTEM_PROMPT,
            prompt=build_prompt(
                segments,
                language=transcript.language,
                duration_seconds=transcript.duration_seconds,
                min_seconds=self._rules.min_seconds,
                max_seconds=self._rules.max_seconds,
                max_count=self._rules.max_count,
            ),
            output_type=ClipPicks,
        )

        clips = self._select(video_id, picks, transcript)
        if clips:
            self._repo.add_all(clips)
        return self._to_list(clips)

    def list_for_video(self, video_id: uuid.UUID) -> ClipList:
        self._ensure_video(video_id)
        return self._to_list(self._repo.list_by_video(video_id))

    def get(self, clip_id: uuid.UUID) -> ClipOut:
        return self._to_out(self._get_clip(clip_id))

    def render(self, clip_id: uuid.UUID, aspect: ClipAspect | None = None, force: bool = False) -> ClipOut:
        """Render the clip; returns the stored file if it already has this aspect, unless `force` is set."""
        aspect = aspect or self._default_aspect
        clip = self._get_clip(clip_id)
        if clip.storage_key is not None and clip.aspect == aspect and not force:
            return self._to_out(clip)
        old_key = clip.storage_key

        video = self._video_repo.get(clip.video_id)
        if video is None:
            raise VideoNotFound(clip.video_id)

        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / f"source{PurePosixPath(video.storage_key).suffix}"
            output = Path(tmp) / "clip.mp4"
            self._storage.download(video.storage_key, source)
            info = self._video_processor.probe(source)
            words = self._clip_words(clip)
            crop, framing = self._crop(clip, aspect, source, info, words)
            width, height = (crop.output_width, crop.output_height) if crop else (info.width, info.height)
            subtitles = self._write_captions(clip, words, width, height, Path(tmp) / "captions.ass")
            self._video_processor.cut(
                source, output, clip.start_seconds, clip.end_seconds, crop=crop, subtitles=subtitles
            )
            with output.open("rb") as data:
                key = self._storage.save(StorageFolder.CLIPS, data, content_type="video/mp4")

        clip.storage_key = key
        clip.status = ClipStatus.RENDERED
        clip.aspect = aspect
        clip.framing = framing
        try:
            self._repo.save(clip)
        except Exception:
            # don't leave an orphan file in storage
            try:
                self._storage.delete(key)
            except StorageError:
                logger.exception("Could not remove orphan clip file %s after a failed save", key)
            raise

        if old_key is not None:
            try:
                self._storage.delete(old_key)
            except StorageError:
                logger.exception("Could not remove replaced clip file %s", old_key)
        return self._to_out(clip)

    def _crop(
        self, clip: Clip, aspect: ClipAspect, source: Path, info: MediaInfo, words: list[CaptionWord] | None
    ) -> tuple[Crop | None, ClipFraming | None]:
        if aspect is ClipAspect.ORIGINAL:
            return None, None
        centre = centre_crop(info.width, info.height, VERTICAL_OUTPUT_WIDTH, VERTICAL_OUTPUT_HEIGHT)
        if self._face_tracking is None or (centre.width, centre.height) == (info.width, info.height):
            return centre, ClipFraming.CENTRE  # tracking off, or the whole frame already fits
        try:
            plan = self._face_crop(clip, source, info, words)
        except (FaceDetectionError, MediaError):
            # a centred clip beats a failed render
            logger.exception("Face tracking failed for clip %s; using a centre crop", clip.id)
            return centre, ClipFraming.CENTRE
        if plan is None:
            return centre, ClipFraming.CENTRE
        return plan.crop, ClipFraming.SPEAKER if plan.followed_speaker else ClipFraming.FACE

    def _face_crop(
        self, clip: Clip, source: Path, info: MediaInfo, words: list[CaptionWord] | None
    ) -> FacePlan | None:
        tracking = self._face_tracking
        # who is talking needs the words' timing; without a transcript it falls back to the biggest face
        speech = [(w.start, w.end) for w in words] if tracking.follow_speaker and words else None
        samples = []
        for frame in self._video_processor.sample_frames(
            source, clip.start_seconds, clip.end_seconds, tracking.sample_fps, tracking.sample_width
        ):
            faces = tracking.detector.detect(frame.image)
            scale = info.width / frame.image.shape[1]  # sampled pixels -> source pixels
            samples.append(
                FaceSample(
                    time=frame.time,
                    faces=tuple(f.scaled(scale) for f in faces),
                    mouths=tuple(mouth_patch(frame.image, f) for f in faces) if speech else (),
                )
            )
        cuts = self._video_processor.scene_cuts(source, clip.start_seconds, clip.end_seconds)
        return plan_face_crop(
            info.width,
            info.height,
            VERTICAL_OUTPUT_WIDTH,
            VERTICAL_OUTPUT_HEIGHT,
            samples,
            cuts,
            duration=clip.end_seconds - clip.start_seconds,
            speech=speech,
            min_score=tracking.min_score,
        )

    def _clip_words(self, clip: Clip) -> list[CaptionWord] | None:
        """Words spoken in the clip, timed from its first frame; None if the video has no transcript."""
        transcript = self._transcript_repo.get_by_video(clip.video_id)
        if transcript is None:
            return None
        return self._caption_words(transcript.segments, clip.start_seconds, clip.end_seconds)

    def _write_captions(
        self, clip: Clip, words: list[CaptionWord] | None, width: int, height: int, dest: Path
    ) -> Path | None:
        if self._caption_generator is None:
            return None
        if words is None:
            logger.warning("Clip %s rendered without captions: its video has no transcript", clip.id)
            return None
        if not words:
            return None
        self._caption_generator.write(words, width, height, dest)
        return dest

    @staticmethod
    def _caption_words(segments: list[dict[str, Any]], clip_start: float, clip_end: float) -> list[CaptionWord]:
        """Words spoken inside the clip, timed from its first frame."""
        clip_length = clip_end - clip_start
        return [
            CaptionWord(
                text=word["text"].strip(),
                start=max(0.0, word["start"] - clip_start),
                end=min(clip_length, word["end"] - clip_start),
            )
            for segment in segments
            for word in segment["words"]
            if word["text"].strip() and word["end"] > clip_start and word["start"] < clip_end
        ]

    def _select(self, video_id: uuid.UUID, picks: ClipPicks, transcript: Transcript) -> list[Clip]:
        chosen: list[Clip] = []
        for pick in sorted(picks.clips, key=lambda p: p.score, reverse=True):
            if len(chosen) == self._rules.max_count:
                break
            span = self._span(pick, transcript.segments, transcript.duration_seconds)
            if span is None:
                continue
            if any(span.start < c.end_seconds and c.start_seconds < span.end for c in chosen):
                logger.info("Dropped clip pick %s: overlaps a better clip", pick)
                continue
            chosen.append(
                Clip(
                    video_id=video_id,
                    start_seconds=span.start,
                    end_seconds=span.end,
                    title=pick.title.strip()[:CLIP_TITLE_MAX_LENGTH] or "Untitled clip",
                    reason=pick.reason.strip(),
                    score=min(max(pick.score, MIN_SCORE), MAX_SCORE),
                    text=span.text,
                    model=self._llm.model_name,
                )
            )
        return sorted(chosen, key=lambda c: c.start_seconds)

    def _span(self, pick: ClipPick, segments: list[dict[str, Any]], duration: float) -> _Span | None:
        if not 0 <= pick.start_segment <= pick.end_segment < len(segments):
            logger.info("Dropped clip pick %s: segment numbers out of range", pick)
            return None

        chosen = segments[pick.start_segment : pick.end_segment + 1]
        words = [word for segment in chosen for word in segment["words"]]
        # Words are tighter than segments: segments can include silence at their edges.
        start = words[0]["start"] if words else chosen[0]["start"]
        end = words[-1]["end"] if words else chosen[-1]["end"]

        length = end - start
        if not self._rules.min_seconds <= length <= self._rules.max_seconds:
            logger.info("Dropped clip pick %s: %.1fs is outside the allowed length", pick, length)
            return None

        return _Span(
            start=round(max(0.0, start - CLIP_START_PADDING_SECONDS), 3),
            end=round(min(duration, end + CLIP_END_PADDING_SECONDS), 3),
            text=" ".join(segment["text"] for segment in chosen),
        )

    def _get_clip(self, clip_id: uuid.UUID) -> Clip:
        clip = self._repo.get(clip_id)
        if clip is None:
            raise ClipNotFound(clip_id)
        return clip

    def _ensure_video(self, video_id: uuid.UUID) -> None:
        if self._video_repo.get(video_id) is None:
            raise VideoNotFound(video_id)

    def _to_list(self, clips: list[Clip]) -> ClipList:
        return ClipList(items=[self._to_out(clip) for clip in clips])

    def _to_out(self, clip: Clip) -> ClipOut:
        url = download_url = None
        if clip.storage_key:
            url = self._storage.get_url(clip.storage_key, self._url_expiry_seconds)
            download_url = self._storage.get_url(
                clip.storage_key, self._url_expiry_seconds, download_name=self._download_name(clip)
            )
        return ClipOut(
            id=clip.id,
            video_id=clip.video_id,
            start_seconds=clip.start_seconds,
            end_seconds=clip.end_seconds,
            title=clip.title,
            reason=clip.reason,
            score=clip.score,
            text=clip.text,
            model=clip.model,
            status=clip.status,
            aspect=clip.aspect,
            framing=clip.framing,
            url=url,
            download_url=download_url,
            created_at=clip.created_at,
        )

    @staticmethod
    def _download_name(clip: Clip) -> str:
        title = re.sub(r'[\x00-\x1f<>:"/\\|?*]+', " ", clip.title)
        return f"{' '.join(title.split())[:100].strip(' .') or 'clip'}.mp4"
