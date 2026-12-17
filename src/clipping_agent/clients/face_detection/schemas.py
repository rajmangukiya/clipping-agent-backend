from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class FaceBox:
    """A face in image pixels (top-left corner and size)."""

    x: float
    y: float
    width: float
    height: float
    score: float  # 0..1

    @property
    def centre_x(self) -> float:
        return self.x + self.width / 2

    @property
    def centre_y(self) -> float:
        return self.y + self.height / 2
