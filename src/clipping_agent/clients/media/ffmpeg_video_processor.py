import json
import re
import subprocess
from pathlib import Path

from clipping_agent.clients.media.base import VideoProcessor
from clipping_agent.clients.media.schemas import Crop, MediaInfo
from clipping_agent.clients.media.exceptions import InvalidMedia, MediaError

_TIMEOUT_BASE_SECONDS = 60
_TIMEOUT_PER_CLIP_SECOND = 10
_PROBE_TIMEOUT_SECONDS = 60
_CUT_TOLERANCE_SECONDS = 0.5
_SAFE_FILE_NAME = re.compile(r"^[A-Za-z0-9._-]+$")


class FfmpegVideoProcessor(VideoProcessor):
    """Runs ffmpeg/ffprobe. Re-encodes so cuts are frame-accurate (a stream copy snaps to keyframes)."""

    def __init__(
        self,
        ffmpeg_path: str = "ffmpeg",
        ffprobe_path: str = "ffprobe",
        preset: str = "veryfast",
        crf: int = 20,
    ) -> None:
        self._ffmpeg = ffmpeg_path
        self._ffprobe = ffprobe_path
        self._preset = preset
        self._crf = crf

    def probe(self, path: Path) -> MediaInfo:
        command = [
            self._ffprobe, "-v", "error",
            "-show_entries", "format=duration:stream=codec_type,width,height:stream_side_data=rotation",
            "-of", "json", str(path),
        ]  # fmt: skip
        data = json.loads(self._run(command, timeout=_PROBE_TIMEOUT_SECONDS, failure=InvalidMedia) or "{}")
        streams = data.get("streams", [])
        video = next((s for s in streams if s.get("codec_type") == "video" and s.get("width")), None)
        if video is None:
            raise InvalidMedia(f"{path.name} has no video stream")
        try:
            duration = float(data["format"]["duration"])
        except (KeyError, TypeError, ValueError):
            raise InvalidMedia(f"{path.name} has no readable duration") from None
        width, height = int(video["width"]), int(video["height"])
        # Phone videos are often stored sideways with a rotation tag; ffmpeg turns them upright.
        rotation = next((int(s.get("rotation", 0)) for s in video.get("side_data_list", [])), 0)
        if abs(rotation) % 180 == 90:
            width, height = height, width
        return MediaInfo(
            duration=duration,
            width=width,
            height=height,
            has_audio=any(s.get("codec_type") == "audio" for s in streams),
        )

    def cut(
        self,
        source: Path,
        dest: Path,
        start: float,
        end: float,
        crop: Crop | None = None,
        subtitles: Path | None = None,
    ) -> None:
        if end <= start:
            raise MediaError(f"Cannot cut {source.name}: end ({end}s) must be after start ({start}s)")

        duration = end - start
        video_filters: list[str] = []
        workdir = dest.parent
        if crop is not None:
            # crop before subtitles so captions are laid out on the final frame
            video_filters += [
                f"crop={crop.width}:{crop.height}:{crop.x}:{crop.y}",
                f"scale={crop.output_width}:{crop.output_height}:flags=lanczos",
                "setsar=1",
            ]
        if subtitles is not None:
            if not subtitles.is_file():
                raise MediaError(f"Subtitle file not found: {subtitles}")
            # ffmpeg filter syntax treats : ' , as special: run in the file's folder and pass a bare name
            if not _SAFE_FILE_NAME.match(subtitles.name):
                raise MediaError(
                    f"Subtitle file name must use only letters, digits, '.', '_' or '-': {subtitles.name}"
                )
            workdir = subtitles.parent
            video_filters.append(f"subtitles=filename={subtitles.name}")

        command = [
            self._ffmpeg,
            "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
            # -ss before -i seeks fast; with re-encoding it is still frame-accurate
            "-ss", f"{start:.3f}",
            "-i", str(source.resolve()),
            "-t", f"{duration:.3f}",
            "-map", "0:v:0", "-map", "0:a:0?",
            *(["-vf", ",".join(video_filters)] if video_filters else []),
            "-c:v", "libx264", "-preset", self._preset, "-crf", str(self._crf),
            "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "160k",
            "-movflags", "+faststart",
            str(dest.resolve()),
        ]  # fmt: skip
        self._run(command, timeout=_TIMEOUT_BASE_SECONDS + duration * _TIMEOUT_PER_CLIP_SECOND, cwd=workdir)

        # ffmpeg exits 0 even when it writes an empty file, so check the output
        if not dest.is_file() or dest.stat().st_size == 0:
            raise MediaError(f"ffmpeg produced no output for {source.name} ({start:.2f}-{end:.2f}s)")
        try:
            produced = self.probe(dest).duration
        except InvalidMedia as e:
            raise MediaError(
                f"Cut {start:.2f}-{end:.2f}s of {source.name} produced no playable video: "
                "is the clip past the end of the video?"
            ) from e
        if produced < duration - _CUT_TOLERANCE_SECONDS:
            raise MediaError(
                f"Cut {start:.2f}-{end:.2f}s of {source.name} is only {produced:.2f}s long "
                f"(expected {duration:.2f}s): the clip probably runs past the end of the video"
            )

    def _run(
        self,
        command: list[str],
        timeout: float,
        cwd: Path | None = None,
        failure: type[MediaError] = MediaError,
    ) -> str:
        """`failure`: what a non-zero exit means (InvalidMedia when probing user files)."""
        try:
            result = subprocess.run(
                command, check=True, capture_output=True, text=True, timeout=timeout, cwd=cwd
            )
        except FileNotFoundError as e:
            raise MediaError(f"'{command[0]}' not found: install ffmpeg or set FFMPEG_PATH / FFPROBE_PATH") from e
        except subprocess.TimeoutExpired as e:
            raise MediaError(f"{Path(command[0]).name} timed out after {timeout:.0f}s") from e
        except subprocess.CalledProcessError as e:
            details = " | ".join((e.stderr or "").strip().splitlines()[-3:]) or "no error output"
            raise failure(f"{Path(command[0]).name} failed (exit code {e.returncode}): {details}") from e
        return result.stdout
