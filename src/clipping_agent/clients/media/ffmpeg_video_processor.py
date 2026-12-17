import json
import re
import subprocess
from collections.abc import Iterator
from pathlib import Path

import numpy as np

from clipping_agent.clients.media.base import VideoProcessor
from clipping_agent.clients.media.schemas import Crop, MediaInfo, SampledFrame
from clipping_agent.clients.media.exceptions import InvalidMedia, MediaError

_TIMEOUT_BASE_SECONDS = 60
_TIMEOUT_PER_CLIP_SECOND = 10
_PROBE_TIMEOUT_SECONDS = 60
_CUT_TOLERANCE_SECONDS = 0.5
_SAFE_FILE_NAME = re.compile(r"^[A-Za-z0-9._-]+$")
_CROP_PATH_FILE = "crop_path.cmd"
_PTS_TIME = re.compile(r"pts_time:([0-9.]+)")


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

    def sample_frames(self, path: Path, start: float, end: float, fps: float, width: int) -> Iterator[SampledFrame]:
        info = self.probe(path)
        height = max(2, round(width * info.height / info.width / 2) * 2)
        command = [
            self._ffmpeg, "-hide_banner", "-loglevel", "error", "-nostdin",
            # -t before -i: stop reading the source at the end of the range
            "-ss", f"{start:.3f}", "-t", f"{end - start:.3f}", "-i", str(path),
            "-map", "0:v:0", "-vf", f"fps={fps},scale={width}:{height}",
            "-f", "rawvideo", "-pix_fmt", "bgr24", "-",
        ]  # fmt: skip
        frame_size = width * height * 3
        try:
            process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        except FileNotFoundError as e:
            raise MediaError(f"'{self._ffmpeg}' not found: install ffmpeg or set FFMPEG_PATH") from e
        try:
            index = 0
            while True:
                buffer = bytearray(frame_size)
                if process.stdout.readinto(buffer) != frame_size:  # end of stream
                    break
                yield SampledFrame(time=index / fps, image=np.frombuffer(buffer, np.uint8).reshape(height, width, 3))
                index += 1
            stderr = process.stderr.read().decode(errors="replace").strip()
            if process.wait() != 0:
                details = " | ".join(stderr.splitlines()[-3:]) or "no error output"
                raise MediaError(f"Sampling frames of {path.name} failed: {details}")
        finally:
            # the caller may stop early: never leave ffmpeg running
            if process.poll() is None:
                process.kill()
                process.wait()

    def scene_cuts(self, path: Path, start: float, end: float, threshold: float = 5.0) -> list[float]:
        duration = end - start
        command = [
            self._ffmpeg, "-hide_banner", "-loglevel", "error", "-nostdin",
            # -t before -i: as an output limit it is only checked on frames scdet lets through,
            # so ffmpeg would keep decoding past the end until the next cut
            "-ss", f"{start:.3f}", "-t", f"{duration:.3f}", "-i", str(path), "-map", "0:v:0",
            # small frames are enough to see a cut, and much faster. Cuts score ~7-20, ordinary frames < 2.
            "-vf", f"scale=320:-2,scdet=threshold={threshold}:sc_pass=1,metadata=print:file=-",
            "-f", "null", "-",
        ]  # fmt: skip
        output = self._run(command, timeout=_TIMEOUT_BASE_SECONDS + duration * _TIMEOUT_PER_CLIP_SECOND)
        return [t for t in (float(v) for v in _PTS_TIME.findall(output)) if t < duration]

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
        if subtitles is not None:
            workdir = subtitles.parent
        crop_path_file = workdir / _CROP_PATH_FILE
        if crop is not None:
            if not crop.path:
                raise MediaError("Crop has no positions")
            first = crop.path[0]
            if len(crop.path) > 1:
                crop_path_file.write_text(_crop_commands(crop))
                video_filters.append(f"sendcmd=f={_CROP_PATH_FILE}")
            # crop before subtitles so captions are laid out on the final frame
            video_filters += [
                f"crop@reframe={crop.width}:{crop.height}:{first.x}:{first.y}",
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
        try:
            self._run(command, timeout=_TIMEOUT_BASE_SECONDS + duration * _TIMEOUT_PER_CLIP_SECOND, cwd=workdir)
        finally:
            crop_path_file.unlink(missing_ok=True)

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


def _crop_commands(crop: Crop) -> str:
    """sendcmd script: at each position, set x/y to an expression gliding to the next one (t = seconds)."""

    def glide(a: int, b: int, t0: float, t1: float) -> str:
        if a == b or t1 <= t0:
            return str(a)
        return f"{a}+({b - a})*(t-{t0:.3f})/{t1 - t0:.3f}"

    lines = []
    for current, following in zip(crop.path, (*crop.path[1:], crop.path[-1])):
        x = glide(current.x, following.x, current.time, following.time)
        y = glide(current.y, following.y, current.time, following.time)
        lines.append(f"{current.time:.3f} crop@reframe x {x}, crop@reframe y {y};")
    return "\n".join(lines) + "\n"
