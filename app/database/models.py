from datetime import datetime

from sqlalchemy import DateTime, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database.db import Base


class PassObservation(Base):
    __tablename__ = "pass_observations"
    __table_args__ = (
        # Un même passage (train + arrêt + horaire) n'est stocké qu'une fois
        UniqueConstraint("line_id", "journey", "stop", "scheduled_time", name="uq_pass"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    line_id: Mapped[str] = mapped_column(String(10), index=True)
    journey: Mapped[str] = mapped_column(String(255))
    stop: Mapped[str] = mapped_column(String(255))
    destination: Mapped[str | None] = mapped_column(String(255))
    scheduled_time: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expected_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    delay_minutes: Mapped[int | None]
    status: Mapped[str] = mapped_column(String(20))
    observed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Disruption(Base):
    __tablename__ = "disruptions"
    __table_args__ = (
        # Une même perturbation PRIM n'est stockée qu'une fois par ligne
        UniqueConstraint("line_id", "prim_id", name="uq_disruption"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    line_id: Mapped[str] = mapped_column(String(10), index=True)
    prim_id: Mapped[str] = mapped_column(String(255))  # InfoMessageIdentifier
    message: Mapped[str | None] = mapped_column(Text)
    short_message: Mapped[str | None] = mapped_column(Text)
    recorded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    valid_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    observed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
