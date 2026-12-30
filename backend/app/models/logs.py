import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import JSON, Date, DateTime, ForeignKey, Index, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, utc_now, uuid_pk


class MessageLog(Base):
    __tablename__ = "message_logs"
    __table_args__ = (Index("ix_message_logs_member_cat_date", "gym_id", "member_id", "category", "sent_date_ist"),)

    id = uuid_pk()
    gym_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("gyms.id"), nullable=False, index=True)
    member_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("member_profiles.id"), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(32), nullable=False)  # fee_receipt | renewal_reminder | gayab_checkin | diet_sent
    channel: Mapped[str] = mapped_column(String(24), nullable=False)  # whatsapp_click | whatsapp_api
    message_preview: Mapped[str] = mapped_column(Text, nullable=False)
    sent_by_user_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id"), nullable=False)
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    sent_date_ist: Mapped[date] = mapped_column(Date, nullable=False)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = uuid_pk()
    gym_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("gyms.id"), nullable=False, index=True)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id"), nullable=True)
    action: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(48), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(64), nullable=False)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
