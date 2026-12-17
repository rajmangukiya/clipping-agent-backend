import logging
import tempfile
import uuid
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

from clipping_agent.clients.llm.base import LLM
from clipping_agent.clients.captions.base import CaptionGenerator, CaptionWord
from clipping_agent.clients.media.base import VideoProcessor
from clipping_agent.clients.storage.base import Storage, StorageFolder
from clipping_agent.clients.storage.exceptions import StorageError
from clipping_agent.clips.constants import (
    CLIP_END_PADDING_SECONDS,
    CLIP_START_PADDING_SECONDS,
    CLIP_TITLE_MAX_LENGTH,
    ClipStatus,
    MAX_SCORE,
    MIN_SCORE,
)
from clipping_agent.clips.exceptions import ClipNotFound, TranscriptRequired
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
    """Limits every suggested clip must respect (from settings)."""

    min_seconds: float
    max_seconds: float
    max_count: int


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
        caption_generator: CaptionGenerator | None = None,
    ) -> None:
        self._repo = repo
        self._video_repo = video_repo
        self._transcript_repo = transcript_repo
        self._llm = llm
        self._rules = rules
        self._storage = storage
        self._video_processor = video_processor
        self._url_expiry_seconds = url_expiry_seconds
        self._caption_generator = caption_generator  # None: render without captions

    def suggest_for_video(self, video_id: uuid.UUID) -> ClipList:
        """Ask the LLM for the best clips (slow: seconds to a minute) unless they were already suggested."""
        self._ensure_video(video_id)

        existing = self._repo.list_by_video(video_id)
        if existing:
            return self._to_list(existing)

        transcript = self._transcript_repo.get_by_video(video_id)
        if transcript is None:
            raise TranscriptRequired(video_id)

        segments = transcript.segments
        if not segments or transcript.duration_seconds < self._rules.min_seconds:
            return ClipList(items=[])  # nothing anyone could clip: don't pay for an LLM call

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

    def render(self, clip_id: uuid.UUID, force: bool = False) -> ClipOut:
        """Cut the clip out of its video and store it (slow: about the clip's length).

        Returns the stored file if the clip is already rendered, unless `force` is set
        (e.g. to apply a new caption style): then it renders again and replaces the old file.
        """
        clip = self._get_clip(clip_id)
        if clip.storage_key is not None and not force:
            return self._to_out(clip)
        old_key = clip.storage_key

        video = self._video_repo.get(clip.video_id)
        if video is None:  # cannot happen while the foreign key holds, but don't assume
            raise VideoNotFound(clip.video_id)

        # ffmpeg needs real files: download the source, cut locally, upload the result.
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / f"source{PurePosixPath(video.storage_key).suffix}"
            output = Path(tmp) / "clip.mp4"
            self._storage.download(video.storage_key, source)
            subtitles = self._write_captions(clip, source, Path(tmp) / "captions.ass")
            self._video_processor.cut(source, output, clip.start_seconds, clip.end_seconds, subtitles=subtitles)
            with output.open("rb") as data:
                key = self._storage.save(StorageFolder.CLIPS, data, content_type="video/mp4")

        clip.storage_key = key
        clip.status = ClipStatus.RENDERED
        try:
            self._repo.save(clip)
        except Exception:
            # Don't leave an orphan file in storage if the clip could not be updated.
            try:
                self._storage.delete(key)
            except StorageError:
                logger.exception("Could not remove orphan clip file %s after a failed save", key)
            raise

        if old_key is not None:
            # The new file is saved and recorded; the old one is no longer referenced.
            try:
                self._storage.delete(old_key)
            except StorageError:
                logger.exception("Could not remove replaced clip file %s", old_key)
        return self._to_out(clip)

    def _write_captions(self, clip: Clip, source: Path, dest: Path) -> Path | None:
        """Write the clip's caption file to `dest` and return it, or None to render without captions."""
        if self._caption_generator is None:
            return None
        transcript = self._transcript_repo.get_by_video(clip.video_id)
        if transcript is None:
            logger.warning("Clip %s rendered without captions: its video has no transcript", clip.id)
            return None
        words = self._caption_words(transcript.segments, clip.start_seconds, clip.end_seconds)
        if not words:
            return None  # nothing is said in this clip
        width, height = self._video_processor.video_size(source)
        self._caption_generator.write(words, width, height, dest)
        return dest

    @staticmethod
    def _caption_words(segments: list[dict[str, Any]], clip_start: float, clip_end: float) -> list[CaptionWord]:
        """The transcript words spoken inside the clip, timed from the clip's first frame."""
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

    # --- turning the LLM's picks into clips ----------------------------------------------

    def _select(self, video_id: uuid.UUID, picks: ClipPicks, transcript: Transcript) -> list[Clip]:
        """Keep only valid, non-overlapping picks, best score first, up to max_count."""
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
        """Segment numbers -> exact times, or None (logged) if the pick breaks the rules."""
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

    # --- helpers -------------------------------------------------------------------------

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
        url = self._storage.get_url(clip.storage_key, self._url_expiry_seconds) if clip.storage_key else None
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
            url=url,
            created_at=clip.created_at,
        )
