from datetime import time
from sqlalchemy import Float, Integer, SmallInteger, String, Time
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, uuid_pk


class Gym(Base, TimestampMixin):
    __tablename__ = "gyms"

    id = uuid_pk()
    name: Mapped[str] = mapped_column(String(120), nullable=False, default="Aapka Gym")
    logo_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    accent_color: Mapped[str] = mapped_column(String(16), nullable=False, default="#C6F432")
    opening_time: Mapped[time] = mapped_column(Time, nullable=False, default=time(5, 30))
    weekly_off_weekday: Mapped[int | None] = mapped_column(SmallInteger, nullable=True, default=6)
    morning_cutoff_time: Mapped[time] = mapped_column(Time, nullable=False, default=time(12, 0))
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    checkin_radius_m: Mapped[int] = mapped_column(Integer, nullable=False, default=150)
    gate_qr_token: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
