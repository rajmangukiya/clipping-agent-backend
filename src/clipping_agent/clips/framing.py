import math
import statistics
from collections.abc import Sequence
from dataclasses import dataclass, field

import numpy as np

from clipping_agent.clients.face_detection.schemas import FaceBox
from clipping_agent.clients.media.schemas import Crop, CropPosition
from clipping_agent.clips.speakers import choose_speakers, track_faces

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
# camera positions averaged over this many seconds each side to remove jitter
SMOOTHING_SECONDS = 0.4
# in frames taller than the output, put the face this far down the window
FACE_HEIGHT_IN_WINDOW = 0.4
# a cut becomes a jump: the old position holds until just before it
JUMP_SECONDS = 0.001
# speakers are only chosen in shots where the faces are too far apart this often
APART_SHARE = 0.5


@dataclass(frozen=True, slots=True)
class FaceSample:
    time: float  # seconds from the clip's start
    faces: tuple[FaceBox, ...]  # in source pixels
    mouths: tuple[np.ndarray | None, ...] = field(default=())  # mouth patch per face, for telling who talks


@dataclass(frozen=True, slots=True)
class FacePlan:
    crop: Crop
    followed_speaker: bool  # True if some shot switched between speakers by who was talking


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
    speech: Sequence[tuple[float, float]] | None = None,
    min_score: float = 0.0,
) -> FacePlan | None:
    """A window that follows the main face shot by shot, or whoever is talking when `speech` (word
    times) is given and people sit too far apart to share the window. None if no face was found.
    A person counts once one of their faces scores `min_score`; after that weaker detections of them count too."""
    crop_width, crop_height = _window_size(width, height, output_width, output_height)
    window = (crop_width, crop_height)
    frame = (width, height)
    samples = [_drop_small_faces(s, height) for s in samples]

    boundaries = [0.0, *sorted(c for c in set(cuts) if 0 < c < duration), duration]
    path: list[CropPosition] = []
    found_any = followed_speaker = False
    for shot_start, shot_end in zip(boundaries, boundaries[1:]):
        shot = _confirmed_people([s for s in samples if shot_start <= s.time < shot_end], min_score)
        subjects, switches = _speaker_subjects(shot, window, speech) if speech else (None, [])
        followed_speaker = followed_speaker or subjects is not None
        # a switch between speakers is cut like a camera cut
        pieces = [shot_start, *switches, shot_end]
        for piece_start, piece_end in zip(pieces, pieces[1:]):
            index = [i for i, s in enumerate(shot) if piece_start <= s.time < piece_end]
            piece = [shot[i] for i in index]
            targets = _targets(piece, frame, window, [subjects[i] for i in index] if subjects else None)
            if any(t is not None for t in targets):
                found_any = True
                centres = _follow(piece, targets, window)
            else:
                centres = [(width / 2, height / 2)] * len(piece)
            positions = [
                CropPosition(time=s.time, x=x, y=y)
                for s, (x, y) in zip(piece, (_clamp(c, frame, window) for c in centres))
            ]
            if not positions:  # shorter than one sample
                continue
            if path:
                # hold the previous position until the cut, then jump
                path.append(CropPosition(max(piece_start - JUMP_SECONDS, path[-1].time), path[-1].x, path[-1].y))
            path.append(CropPosition(piece_start, positions[0].x, positions[0].y))
            path.extend(p for p in positions if p.time > piece_start)

    if not found_any or not path:
        return None
    crop = Crop(
        width=crop_width,
        height=crop_height,
        output_width=output_width,
        output_height=output_height,
        path=_drop_still_points(path),
    )
    return FacePlan(crop=crop, followed_speaker=followed_speaker)


def _drop_small_faces(sample: FaceSample, frame_height: int) -> FaceSample:
    return _keep(sample, [i for i, f in enumerate(sample.faces) if f.height >= MIN_FACE_HEIGHT * frame_height])


def _confirmed_people(shot: list[FaceSample], min_score: float) -> list[FaceSample]:
    """Keep the faces of people seen clearly at least once in the shot. Someone side-on or in a cap
    scores around the threshold and would flicker in and out; a blurry shoulder never scores high."""
    if min_score <= 0:
        return shot
    track_ids = track_faces([s.faces for s in shot])
    confirmed = {t for s, ids in zip(shot, track_ids) for f, t in zip(s.faces, ids) if f.score >= min_score}
    return [_keep(s, [i for i, t in enumerate(ids) if t in confirmed]) for s, ids in zip(shot, track_ids)]


def _keep(sample: FaceSample, index: list[int]) -> FaceSample:
    mouths = tuple(sample.mouths[i] for i in index) if sample.mouths else ()
    return FaceSample(sample.time, tuple(sample.faces[i] for i in index), mouths)


def _speaker_subjects(
    shot: Sequence[FaceSample], window: tuple[int, int], speech: Sequence[tuple[float, float]]
) -> tuple[list[FaceBox | None] | None, list[float]]:
    """The talking person's face per sample, and the switch times; (None, []) when the shot needs no choice."""
    if not shot or not any(s.mouths for s in shot):
        return None, []
    apart = sum(1 for s in shot if len(s.faces) > 1 and not _fits(s.faces, window))
    if apart < APART_SHARE * len(shot):
        return None, []  # one person, or everyone fits: group framing already shows the speaker
    track_ids = track_faces([s.faces for s in shot])
    timeline = choose_speakers(
        [s.time for s in shot], track_ids, [s.mouths or (None,) * len(s.faces) for s in shot], speech
    )
    if timeline is None:
        return None, []
    subjects = [
        next((f for f, t in zip(s.faces, ids) if t == subject), None)
        for s, ids, subject in zip(shot, track_ids, timeline.subjects)
    ]
    return subjects, timeline.switches


def _fits(faces: Sequence[FaceBox], window: tuple[int, int]) -> bool:
    left, right = min(f.x for f in faces), max(f.x + f.width for f in faces)
    top, bottom = min(f.y for f in faces), max(f.y + f.height for f in faces)
    return right - left <= GROUP_FIT * window[0] and bottom - top <= GROUP_FIT * window[1]


def _targets(
    shot: Sequence[FaceSample],
    frame: tuple[int, int],
    window: tuple[int, int],
    subjects: Sequence[FaceBox | None] | None = None,
) -> list[tuple[float, float] | None]:
    """Where each sample wants the window centred: the whole group if it fits, else the speaker
    (`subjects`, when known), else the main face."""
    crop_width, crop_height = window
    targets: list[tuple[float, float] | None] = []
    previous: tuple[float, float] | None = None
    for i, sample in enumerate(shot):
        faces = sample.faces
        if not faces:
            targets.append(None)
            continue
        subject = subjects[i] if subjects else None
        if _fits(faces, window):
            left, right = min(f.x for f in faces), max(f.x + f.width for f in faces)
            top, bottom = min(f.y for f in faces), max(f.y + f.height for f in faces)
            face_x, face_y = (left + right) / 2, (top + bottom) / 2
        elif subject is not None:
            face_x, face_y = subject.centre_x, subject.centre_y
        elif subjects is not None:
            # the speaker was missed in this frame: hold on them rather than jump to someone else
            targets.append(None)
            continue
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
    step = statistics.median(b.time - a.time for a, b in zip(shot, shot[1:])) if len(shot) > 1 else 1.0
    return _smooth(centres, radius=max(1, round(SMOOTHING_SECONDS / max(step, 1e-3))))


def _fill_gaps(targets: list[tuple[float, float] | None]) -> list[tuple[float, float]]:
    """Samples without a face keep the nearest known target (the person looked away for a moment)."""
    known = [t for t in targets if t is not None]
    filled: list[tuple[float, float]] = []
    last = known[0]
    for t in targets:
        last = t if t is not None else last
        filled.append(last)
    return filled


def _smooth(centres: list[tuple[float, float]], radius: int) -> list[tuple[float, float]]:
    smoothed = []
    for i in range(len(centres)):
        near = centres[max(0, i - radius) : i + radius + 1]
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
