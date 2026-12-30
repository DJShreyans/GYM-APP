import uuid
from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, utc_now, uuid_pk


class Attendance(Base):
    __tablename__ = "attendances"
    __table_args__ = (UniqueConstraint("gym_id", "member_id", "attendance_date", name="uq_attendance_member_day"),)

    id = uuid_pk()
    gym_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("gyms.id"), nullable=False, index=True)
    member_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("member_profiles.id"), nullable=False, index=True)
    attendance_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    checked_in_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    batch: Mapped[str] = mapped_column(String(16), nullable=False)  # 'morning' | 'evening'
    source: Mapped[str] = mapped_column(String(16), nullable=False)  # 'qr' | 'manual'
    marked_by_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id"), nullable=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    within_geofence: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
