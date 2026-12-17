from abc import ABC, abstractmethod
from collections.abc import Sequence
from pathlib import Path

from clipping_agent.clients.captions.schemas import CaptionWord


class CaptionGenerator(ABC):
    """Timed words in, subtitle file out. Raises CaptionError on failure."""

    @abstractmethod
    def write(self, words: Sequence[CaptionWord], width: int, height: int, dest: Path) -> None:
        """Write captions for `words` to `dest`, sized for a `width` x `height` video."""
