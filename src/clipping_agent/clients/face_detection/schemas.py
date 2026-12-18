from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class FaceBox:
    """A face in image pixels (top-left corner and size)."""

    x: float
    y: float
    width: float
    height: float
    score: float  # 0..1
    # (x, y) of: right eye, left eye, nose tip, right mouth corner, left mouth corner (the person's right/left)
    landmarks: tuple[tuple[float, float], ...] = ()

    @property
    def centre_x(self) -> float:
        return self.x + self.width / 2

    @property
    def centre_y(self) -> float:
        return self.y + self.height / 2

    def scaled(self, factor: float) -> "FaceBox":
        return FaceBox(
            x=self.x * factor,
            y=self.y * factor,
            width=self.width * factor,
            height=self.height * factor,
            score=self.score,
            landmarks=tuple((x * factor, y * factor) for x, y in self.landmarks),
        )
