from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True, slots=True)
class MediaInfo:
    duration: float
    width: int  # as displayed (rotation applied)
    height: int
    has_audio: bool


@dataclass(frozen=True, slots=True)
class CropPosition:
    time: float  # seconds from the start of the cut
    x: int  # top-left corner of the window, in displayed pixels
    y: int


@dataclass(frozen=True, slots=True)
class Crop:
    """A width x height window scaled to the output size. It moves along `path`: linearly from one
    position to the next, holding the last. One position = a fixed crop."""

    width: int
    height: int
    output_width: int
    output_height: int
    path: tuple[CropPosition, ...]


@dataclass(frozen=True, slots=True)
class SampledFrame:
    time: float  # seconds from the start of the sampled range
    image: np.ndarray  # BGR uint8, height x width x 3
