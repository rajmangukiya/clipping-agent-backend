import json
import re
import subprocess
from pathlib import Path

from clipping_agent.clients.media.base import VideoProcessor
from clipping_agent.clients.media.exceptions import MediaError

# Give up if encoding takes longer than this many seconds per second of clip (plus a base).
_TIMEOUT_BASE_SECONDS = 60
_TIMEOUT_PER_CLIP_SECOND = 10
_PROBE_TIMEOUT_SECONDS = 60
# How much shorter than requested a cut may come out (audio/video frame rounding).
_CUT_TOLERANCE_SECONDS = 0.5
# Subtitle file names allowed inside a filter expression (no characters ffmpeg treats as syntax).
_SAFE_FILE_NAME = re.compile(r"^[A-Za-z0-9._-]+$")


class FfmpegVideoProcessor(VideoProcessor):
    """Runs the ffmpeg command-line tool.

    Clips are re-encoded (not stream-copied): slower, but cuts land on the exact frame,
    while a stream copy can only start at a keyframe, often seconds away.
    """

    def __init__(
        self,
        ffmpeg_path: str = "ffmpeg",
        ffprobe_path: str = "ffprobe",
        preset: str = "veryfast",
        crf: int = 20,
    ) -> None:
        self._ffmpeg = ffmpeg_path
        self._ffprobe = ffprobe_path
        self._preset = preset  # speed vs file size: ultrafast ... veryslow
        self._crf = crf  # quality: lower = better and bigger (18-23 is typical)

    def duration(self, path: Path) -> float:
        command = [
            self._ffprobe, "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(path),
        ]  # fmt: skip
        output = self._run(command, timeout=_PROBE_TIMEOUT_SECONDS).strip()
        try:
            return float(output)
        except ValueError:
            # e.g. "N/A": the file has no playable streams
            raise MediaError(f"{path.name} has no readable duration (ffprobe said {output or 'nothing'!r})") from None

    def cut(
        self,
        source: Path,
        dest: Path,
        start: float,
        end: float,
        subtitles: Path | None = None,
    ) -> None:
        if end <= start:
            raise MediaError(f"Cannot cut {source.name}: end ({end}s) must be after start ({start}s)")

        duration = end - start
        video_filters: list[str] = []
        workdir = dest.parent
        if subtitles is not None:
            if not subtitles.is_file():
                raise MediaError(f"Subtitle file not found: {subtitles}")
            # Filter arguments treat ":", "'", "," and backslashes as syntax. Instead of escaping,
            # ffmpeg runs inside the subtitle file's folder and gets a plain bare name.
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
            # first video stream, first audio stream if there is one
            "-map", "0:v:0", "-map", "0:a:0?",
            *(["-vf", ",".join(video_filters)] if video_filters else []),
            "-c:v", "libx264", "-preset", self._preset, "-crf", str(self._crf),
            "-pix_fmt", "yuv420p",  # plays everywhere (browsers, phones)
            "-c:a", "aac", "-b:a", "160k",
            "-movflags", "+faststart",  # metadata first, so playback starts before the download ends
            str(dest.resolve()),
        ]  # fmt: skip
        self._run(command, timeout=_TIMEOUT_BASE_SECONDS + duration * _TIMEOUT_PER_CLIP_SECOND, cwd=workdir)

        # ffmpeg exits 0 even when it writes an empty file (e.g. start is past the end of the video),
        # so check what actually came out.
        if not dest.is_file() or dest.stat().st_size == 0:
            raise MediaError(f"ffmpeg produced no output for {source.name} ({start:.2f}-{end:.2f}s)")
        try:
            produced = self.duration(dest)
        except MediaError as e:
            raise MediaError(
                f"Cut {start:.2f}-{end:.2f}s of {source.name} produced no playable video: "
                "is the clip past the end of the video?"
            ) from e
        if produced < duration - _CUT_TOLERANCE_SECONDS:
            raise MediaError(
                f"Cut {start:.2f}-{end:.2f}s of {source.name} is only {produced:.2f}s long "
                f"(expected {duration:.2f}s): the clip probably runs past the end of the video"
            )

    def video_size(self, path: Path) -> tuple[int, int]:
        command = [
            self._ffprobe, "-v", "error", "-select_streams", "v:0",
            "-show_entries", "stream=width,height:stream_side_data=rotation",
            "-of", "json", str(path),
        ]  # fmt: skip
        try:
            stream = json.loads(self._run(command, timeout=_PROBE_TIMEOUT_SECONDS))["streams"][0]
            width, height = int(stream["width"]), int(stream["height"])
        except (ValueError, KeyError, IndexError) as e:
            raise MediaError(f"{path.name} has no readable video stream") from e
        # Phone videos are often stored sideways with a rotation tag; ffmpeg turns them upright.
        rotation = next((int(s.get("rotation", 0)) for s in stream.get("side_data_list", [])), 0)
        return (height, width) if abs(rotation) % 180 == 90 else (width, height)

    def _run(self, command: list[str], timeout: float, cwd: Path | None = None) -> str:
        """Run a command and return its standard output."""
        try:
            result = subprocess.run(
                command, check=True, capture_output=True, text=True, timeout=timeout, cwd=cwd
            )
        except FileNotFoundError as e:
            raise MediaError(f"'{command[0]}' not found: install ffmpeg or set FFMPEG_PATH / FFPROBE_PATH") from e
        except subprocess.TimeoutExpired as e:
            raise MediaError(f"{Path(command[0]).name} timed out after {timeout:.0f}s") from e
        except subprocess.CalledProcessError as e:
            # the last lines of ffmpeg's error output say what went wrong
            details = " | ".join((e.stderr or "").strip().splitlines()[-3:]) or "no error output"
            raise MediaError(f"{Path(command[0]).name} failed (exit code {e.returncode}): {details}") from e
        return result.stdout
