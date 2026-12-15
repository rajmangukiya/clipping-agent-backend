import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from clipping_agent.clips.constants import ClipStatus
from clipping_agent.database import Base


class Clip(Base):
    """A moment of a video worth publishing on its own, as suggested by the LLM."""

    __tablename__ = "clips"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    video_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("videos.id", ondelete="CASCADE"), index=True)
    start_seconds: Mapped[float] = mapped_column(Float)
    end_seconds: Mapped[float] = mapped_column(Float)
    title: Mapped[str] = mapped_column(String(200))
    reason: Mapped[str] = mapped_column(Text)
    score: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text)
    model: Mapped[str] = mapped_column(String(100))
    status: Mapped[ClipStatus] = mapped_column(
        # stored as plain text ("suggested"), so adding a status later needs no type change
        Enum(ClipStatus, native_enum=False, length=20, values_callable=lambda e: [m.value for m in e]),
        default=ClipStatus.SUGGESTED,
        server_default=ClipStatus.SUGGESTED.value,
    )
    # where the rendered clip file is; None until it is rendered
    storage_key: Mapped[str | None] = mapped_column(String(512), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
