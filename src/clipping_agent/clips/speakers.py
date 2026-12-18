"""Who is speaking: the face whose mouth moves most while the transcript says someone is talking."""

import bisect
import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from clipping_agent.clients.face_detection.schemas import FaceBox

# mouth patches are compared at this size (width, height) so near and far faces count the same
PATCH_SIZE = (32, 16)
# a face that matches no track within this many face widths starts a new track
TRACK_MAX_JUMP = 0.6
# tracks seen in less of the shot than this are passers-by or false hits
MIN_TRACK_PRESENCE = 0.3
# mouth movement is averaged over this many seconds each side
ACTIVITY_SECONDS = 0.5
# a word counts as speech this long before and after its timestamps
SPEECH_PADDING_SECONDS = 0.15
# the speaker must move their mouth this much more than anyone else...
LEAD_RATIO = 1.3
# ...for this long before the camera switches to them
MIN_LEAD_SECONDS = 1.5
# and the camera stays on someone at least this long
MIN_HOLD_SECONDS = 1.5


@dataclass(frozen=True, slots=True)
class SpeakerTimeline:
    """Which tracked face to follow at each sample, and where the camera should cut between them."""

    subjects: list[int | None]  # track id per sample; None = no speaker decision
    switches: list[float]  # seconds (from the clip's start) where the subject changes


def mouth_patch(image: np.ndarray, face: FaceBox) -> np.ndarray | None:
    """The lips and chin as a small, brightness-normalised grey patch, placed by the face's landmarks.

    Only the mouth: subtracting eye-area movement to cancel head shakes also cancels animated
    speakers, who move their head the most (tested on a 6-person podcast)."""
    if len(face.landmarks) < 5:
        return None
    (nose_x, nose_y), (right_x, right_y), (left_x, left_y) = face.landmarks[2], face.landmarks[3], face.landmarks[4]
    mouth_x, mouth_y = (right_x + left_x) / 2, (right_y + left_y) / 2
    half_width = max(abs(left_x - right_x), 1.0) * 0.8
    drop = max(mouth_y - nose_y, 1.0)  # nose-to-mouth distance: the region scales with the face
    x0, y0, x1, y1 = mouth_x - half_width, nose_y + 0.4 * drop, mouth_x + half_width, mouth_y + 1.1 * drop
    height, width = image.shape[:2]
    x0, x1 = int(max(0, x0)), int(min(width, x1))
    y0, y1 = int(max(0, y0)), int(min(height, y1))
    if x1 - x0 < 4 or y1 - y0 < 4:
        return None
    region = image[y0:y1, x0:x1].astype(np.float32) @ np.array([0.114, 0.587, 0.299], dtype=np.float32)
    rows = np.linspace(0, region.shape[0] - 1, PATCH_SIZE[1]).astype(int)
    cols = np.linspace(0, region.shape[1] - 1, PATCH_SIZE[0]).astype(int)
    patch = region[rows][:, cols]
    return (patch - patch.mean()) / (patch.std() + 1.0)


def track_faces(faces_per_sample: Sequence[Sequence[FaceBox]]) -> list[list[int]]:
    """A track id for every face, the same id for the same person from sample to sample (by position)."""
    ids: list[list[int]] = []
    last_seen: dict[int, FaceBox] = {}
    next_id = 0
    for faces in faces_per_sample:
        taken: set[int] = set()
        sample_ids = [0] * len(faces)
        # biggest faces pick first: they are the surest matches
        for i in sorted(range(len(faces)), key=lambda i: -faces[i].width * faces[i].height):
            face = faces[i]
            best, best_distance = None, math.inf
            for track_id, seen in last_seen.items():
                if track_id in taken:
                    continue
                distance = math.hypot(face.centre_x - seen.centre_x, face.centre_y - seen.centre_y)
                if distance < best_distance and distance <= TRACK_MAX_JUMP * max(face.width, seen.width):
                    best, best_distance = track_id, distance
            if best is None:
                best, next_id = next_id, next_id + 1
            taken.add(best)
            last_seen[best] = face
            sample_ids[i] = best
        ids.append(sample_ids)
    return ids


def choose_speakers(
    times: Sequence[float],
    track_ids: Sequence[Sequence[int]],
    mouths: Sequence[Sequence[np.ndarray | None]],
    speech: Sequence[tuple[float, float]],
) -> SpeakerTimeline | None:
    """Follow whoever is talking, switching only after a clear, sustained lead. None if it cannot tell."""
    if not times:
        return None
    counts: dict[int, int] = {}
    for ids in track_ids:
        for track_id in ids:
            counts[track_id] = counts.get(track_id, 0) + 1
    people = [t for t, n in counts.items() if n >= MIN_TRACK_PRESENCE * len(times)]
    if len(people) < 2:
        return None

    motion = _motion(times, track_ids, mouths, people)
    speaking = [_is_speech(t, speech) for t in times]
    activity = _activity(times, motion, speaking, people)
    leaders = [_leader(a) if s else None for a, s in zip(activity, speaking)]
    if all(leader is None for leader in leaders):
        return None
    return _timeline(times, leaders)


def _motion(times, track_ids, mouths, people) -> list[dict[int, float]]:
    """How much each person's mouth changed since the previous sample."""
    previous: dict[int, tuple[float, np.ndarray]] = {}
    motion: list[dict[int, float]] = []
    max_gap = 2.5 * (np.median(np.diff(times)) if len(times) > 1 else 1.0)
    for time, ids, patches in zip(times, track_ids, mouths):
        values = {}
        for track_id, patch in zip(ids, patches):
            if track_id not in people or patch is None:
                continue
            before = previous.get(track_id)
            if before is not None and time - before[0] <= max_gap:
                values[track_id] = float(np.abs(patch - before[1]).mean())
            previous[track_id] = (time, patch)
        motion.append(values)
    return motion


def _activity(times, motion, speaking, people) -> list[dict[int, float]]:
    """Mouth movement averaged around each sample, counting only moments of speech."""
    activity = []
    for time in times:
        sums = {p: 0.0 for p in people}
        seen = {p: 0 for p in people}
        first = bisect.bisect_left(times, time - ACTIVITY_SECONDS)
        last = bisect.bisect_right(times, time + ACTIVITY_SECONDS)
        for j in range(first, last):
            if not speaking[j]:
                continue
            for p, value in motion[j].items():
                sums[p] += value
                seen[p] += 1
        activity.append({p: sums[p] / seen[p] for p in people if seen[p]})
    return activity


def _leader(activity: dict[int, float]) -> int | None:
    if not activity:
        return None
    ranked = sorted(activity.items(), key=lambda item: -item[1])
    top, top_value = ranked[0]
    # someone whose mouth cannot be seen right now neither leads nor blocks a lead
    runner_up = ranked[1][1] if len(ranked) > 1 else 0.0
    return top if top_value >= LEAD_RATIO * runner_up and top_value > 0 else None


def _timeline(times: Sequence[float], leaders: list[int | None]) -> SpeakerTimeline:
    # Runs of one leader; silence and unclear moments neither break nor extend a run.
    runs: list[tuple[int, float, float]] = []  # (leader, first time, last time)
    for time, leader in zip(times, leaders):
        if leader is None:
            continue
        if runs and runs[-1][0] == leader:
            runs[-1] = (leader, runs[-1][1], time)
        else:
            runs.append((leader, time, time))

    # Start on the first clear lead, so a noisy first moment cannot win; a shot with no clear
    # lead at all (short cutaways) goes to whoever led longest.
    opening = next((i for i, (_, start, end) in enumerate(runs) if end - start >= MIN_LEAD_SECONDS), None)
    if opening is None:
        lead: dict[int, float] = {}
        for leader, start, end in runs:
            lead[leader] = lead.get(leader, 0.0) + end - start
        first, later = max(lead, key=lambda leader: lead[leader]), []
    else:
        first, later = runs[opening][0], runs[opening + 1 :]
    subject = first
    switches: list[float] = []
    changes: list[tuple[float, int]] = []
    last_switch = times[0]
    for leader, start, end in later:
        if leader == subject or end - start < MIN_LEAD_SECONDS or start - last_switch < MIN_HOLD_SECONDS:
            continue
        # we plan after the fact, so cut where the new speaker's lead began, not 1.5 s later
        subject, last_switch = leader, start
        switches.append(start)
        changes.append((start, leader))

    subjects: list[int | None] = []
    current, pending = first, list(changes)
    for time in times:
        while pending and time >= pending[0][0]:
            current = pending.pop(0)[1]
        subjects.append(current)
    return SpeakerTimeline(subjects=subjects, switches=switches)


def _is_speech(time: float, speech: Sequence[tuple[float, float]]) -> bool:
    return any(start - SPEECH_PADDING_SECONDS <= time <= end + SPEECH_PADDING_SECONDS for start, end in speech)
