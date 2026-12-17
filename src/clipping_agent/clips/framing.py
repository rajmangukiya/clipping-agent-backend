import math
import statistics
from collections.abc import Sequence
from dataclasses import dataclass

from clipping_agent.clients.face_detection.schemas import FaceBox
from clipping_agent.clients.media.schemas import Crop, CropPosition

# faces smaller than this share of the frame height are background people or false hits
MIN_FACE_HEIGHT = 0.04
# everyone is framed together if they fit in this share of the window
GROUP_FIT = 0.8
# the camera holds still while the target stays within this share of the window from its centre...
DEAD_ZONE = 0.12
# ...and once moving, keeps going until it is this close
SETTLE_ZONE = 0.03
# how quickly the camera closes the gap (seconds to cover ~63% of it)
FOLLOW_SECONDS = 0.5
# top speed, in window widths/heights per second
MAX_SPEED = 0.8
# the first second of a shot decides where the camera starts
OPENING_SECONDS = 1.0
# window samples averaged on each side to remove jitter
SMOOTHING_RADIUS = 2
# in frames taller than the output, put the face this far down the window
FACE_HEIGHT_IN_WINDOW = 0.4
# a cut becomes a jump: the old position holds until just before it
JUMP_SECONDS = 0.001


@dataclass(frozen=True, slots=True)
class FaceSample:
    time: float  # seconds from the clip's start
    faces: tuple[FaceBox, ...]  # in source pixels


def centre_crop(width: int, height: int, output_width: int, output_height: int) -> Crop:
    """The largest centred region of a width x height frame with the output's shape."""
    crop_width, crop_height = _window_size(width, height, output_width, output_height)
    return Crop(
        width=crop_width,
        height=crop_height,
        output_width=output_width,
        output_height=output_height,
        path=(CropPosition(time=0.0, x=(width - crop_width) // 2, y=(height - crop_height) // 2),),
    )


def plan_face_crop(
    width: int,
    height: int,
    output_width: int,
    output_height: int,
    samples: Sequence[FaceSample],
    cuts: Sequence[float],
    duration: float,
) -> Crop | None:
    """A window that follows the main face, shot by shot; None if no face was found anywhere."""
    crop_width, crop_height = _window_size(width, height, output_width, output_height)
    window = (crop_width, crop_height)
    frame = (width, height)

    boundaries = [0.0, *sorted(c for c in set(cuts) if 0 < c < duration), duration]
    path: list[CropPosition] = []
    found_any = False
    for shot_start, shot_end in zip(boundaries, boundaries[1:]):
        shot = [s for s in samples if shot_start <= s.time < shot_end]
        targets = _targets(shot, frame, window)
        if any(t is not None for t in targets):
            found_any = True
            centres = _follow(shot, targets, window)
        else:
            centres = [(width / 2, height / 2)] * len(shot)
        positions = [
            CropPosition(time=s.time, x=x, y=y)
            for s, (x, y) in zip(shot, (_clamp(c, frame, window) for c in centres))
        ]
        if not positions:  # shot shorter than one sample
            continue
        if path:
            # hold the previous shot until the cut, then jump
            path.append(CropPosition(max(shot_start - JUMP_SECONDS, path[-1].time), path[-1].x, path[-1].y))
        path.append(CropPosition(shot_start, positions[0].x, positions[0].y))
        path.extend(p for p in positions if p.time > shot_start)

    if not found_any or not path:
        return None
    return Crop(
        width=crop_width,
        height=crop_height,
        output_width=output_width,
        output_height=output_height,
        path=_drop_still_points(path),
    )


def _targets(
    shot: Sequence[FaceSample], frame: tuple[int, int], window: tuple[int, int]
) -> list[tuple[float, float] | None]:
    """Where each sample wants the window centred: the whole group if it fits, else the main face."""
    width, height = frame
    crop_width, crop_height = window
    targets: list[tuple[float, float] | None] = []
    previous: tuple[float, float] | None = None
    for sample in shot:
        faces = [f for f in sample.faces if f.height >= MIN_FACE_HEIGHT * height]
        if not faces:
            targets.append(None)
            continue
        left = min(f.x for f in faces)
        right = max(f.x + f.width for f in faces)
        top = min(f.y for f in faces)
        bottom = max(f.y + f.height for f in faces)
        if right - left <= GROUP_FIT * crop_width and bottom - top <= GROUP_FIT * crop_height:
            face_x, face_y = (left + right) / 2, (top + bottom) / 2
        else:
            # Biggest, surest face, but stay with the one already followed unless another clearly wins.
            def weight(f: FaceBox) -> float:
                near = previous is not None and abs(f.centre_x - previous[0]) < crop_width / 4
                return f.width * f.height * f.score**2 * (2 if near else 1)

            main = max(faces, key=weight)
            face_x, face_y = main.centre_x, main.centre_y
        # centre of a window that puts the face a bit above the middle
        target = (face_x, face_y + (0.5 - FACE_HEIGHT_IN_WINDOW) * crop_height)
        targets.append(target)
        previous = target
    return targets


def _follow(
    shot: Sequence[FaceSample], targets: list[tuple[float, float] | None], window: tuple[int, int]
) -> list[tuple[float, float]]:
    """A calm camera: hold inside the dead zone, ease towards the target outside it, then smooth."""
    filled = _fill_gaps(targets)
    opening = [t for s, t in zip(shot, filled) if s.time - shot[0].time < OPENING_SECONDS]
    camera = [statistics.median(t[0] for t in opening), statistics.median(t[1] for t in opening)]
    moving = [False, False]
    centres = [tuple(camera)]
    for i in range(1, len(shot)):
        dt = shot[i].time - shot[i - 1].time
        for axis in (0, 1):
            size = window[axis]
            gap = filled[i][axis] - camera[axis]
            if abs(gap) > DEAD_ZONE * size:
                moving[axis] = True
            elif abs(gap) < SETTLE_ZONE * size:
                moving[axis] = False
            if moving[axis]:
                step = gap * (1 - math.exp(-dt / FOLLOW_SECONDS))
                limit = MAX_SPEED * size * dt
                camera[axis] += max(-limit, min(limit, step))
        centres.append(tuple(camera))
    return _smooth(centres)


def _fill_gaps(targets: list[tuple[float, float] | None]) -> list[tuple[float, float]]:
    """Samples without a face keep the nearest known target (the person looked away for a moment)."""
    known = [t for t in targets if t is not None]
    filled: list[tuple[float, float]] = []
    last = known[0]
    for t in targets:
        last = t if t is not None else last
        filled.append(last)
    return filled


def _smooth(centres: list[tuple[float, float]]) -> list[tuple[float, float]]:
    smoothed = []
    for i in range(len(centres)):
        near = centres[max(0, i - SMOOTHING_RADIUS) : i + SMOOTHING_RADIUS + 1]
        smoothed.append((sum(c[0] for c in near) / len(near), sum(c[1] for c in near) / len(near)))
    return smoothed


def _clamp(centre: tuple[float, float], frame: tuple[int, int], window: tuple[int, int]) -> tuple[int, int]:
    """Top-left corner of a window centred on `centre`, kept inside the frame."""
    x = round(centre[0] - window[0] / 2)
    y = round(centre[1] - window[1] / 2)
    return max(0, min(frame[0] - window[0], x)), max(0, min(frame[1] - window[1], y))


def _drop_still_points(path: list[CropPosition]) -> tuple[CropPosition, ...]:
    """Remove positions between two identical neighbours: the window is not moving there."""
    kept = [path[0]]
    for i in range(1, len(path) - 1):
        before, here, after = kept[-1], path[i], path[i + 1]
        if (before.x, before.y) == (here.x, here.y) == (after.x, after.y):
            continue
        kept.append(here)
    if len(path) > 1:
        kept.append(path[-1])
    return tuple(kept)


def _window_size(width: int, height: int, output_width: int, output_height: int) -> tuple[int, int]:
    target = output_width / output_height
    if width / height > target:  # too wide: trim the sides
        return _even(height * target), _even(height)
    return _even(width), _even(width / target)  # too tall: trim top and bottom


def _even(value: float) -> int:
    # x264 with yuv420p needs even dimensions
    return max(2, int(value) // 2 * 2)
