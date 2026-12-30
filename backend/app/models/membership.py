import uuid
from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Index, Integer, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, utc_now, uuid_pk


class Plan(Base, TimestampMixin):
    __tablename__ = "plans"

    id = uuid_pk()
    gym_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("gyms.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    duration_months: Mapped[int] = mapped_column(Integer, nullable=False)
    price_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    includes_text: Mapped[str] = mapped_column(String(200), nullable=False)
    badge_text: Mapped[str | None] = mapped_column(String(40), nullable=True)
    includes_diet_plan: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    includes_trainer_support: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    includes_qr_entry: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_default_selected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class Membership(Base, TimestampMixin):
    __tablename__ = "memberships"
    __table_args__ = (Index("ix_memberships_gym_member_end", "gym_id", "member_id", "end_date"),)

    id = uuid_pk()
    gym_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("gyms.id"), nullable=False, index=True)
    member_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("member_profiles.id"), nullable=False, index=True)
    plan_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("plans.id"), nullable=False)
    plan_name_snapshot: Mapped[str] = mapped_column(String(80), nullable=False)
    price_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)  # 'new' | 'renewal'
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="active")  # pending_payment | active | expired | cancelled | payment_failed
    gateway_order_id: Mapped[str | None] = mapped_column(String(120), nullable=True, unique=True)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id"), nullable=True)

    payments: Mapped[list["Payment"]] = relationship(back_populates="membership")


class Payment(Base, TimestampMixin):
    __tablename__ = "payments"
    __table_args__ = (
        Index("ix_payments_gym_paid_date", "gym_id", "paid_date_ist"),
        UniqueConstraint("gym_id", "idempotency_key", name="uq_payments_gym_idempotency"),
    )

    id = uuid_pk()
    gym_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("gyms.id"), nullable=False, index=True)
    membership_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("memberships.id"), nullable=False, index=True)
    member_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("member_profiles.id"), nullable=False, index=True)
    amount_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    mode: Mapped[str] = mapped_column(String(24), nullable=False)  # cash | upi_counter | upi_online
    upi_ref: Mapped[str | None] = mapped_column(String(120), nullable=True)
    gateway_order_id: Mapped[str | None] = mapped_column(String(120), nullable=True, unique=True)
    gateway_payment_id: Mapped[str | None] = mapped_column(String(120), nullable=True, unique=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(120), nullable=True)
    is_reversal: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    reversed_payment_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("payments.id"), nullable=True)
    reversal_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    recorded_by_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id"), nullable=True)
    paid_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    paid_date_ist: Mapped[date] = mapped_column(Date, nullable=False)

    membership: Mapped["Membership"] = relationship(back_populates="payments")
