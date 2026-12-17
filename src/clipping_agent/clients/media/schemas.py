from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class MediaInfo:
    duration: float
    width: int  # as displayed (rotation applied)
    height: int
    has_audio: bool


@dataclass(frozen=True, slots=True)
class Crop:
    """Keep this region of each frame (in displayed pixels), then scale it to the output size."""

    x: int
    y: int
    width: int
    height: int
    output_width: int
    output_height: int
