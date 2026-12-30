import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, utc_now, uuid_pk


class DietPlan(Base, TimestampMixin):
    __tablename__ = "diet_plans"

    id = uuid_pk()
    gym_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("gyms.id"), nullable=False, index=True)
    member_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("member_profiles.id"), nullable=False, index=True)
    trainer_user_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id"), nullable=False)
    target_kcal: Mapped[int | None] = mapped_column(Integer, nullable=True)
    protein_g: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    carbs_g: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    fat_g: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sent_to_member_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    meals: Mapped[list["Meal"]] = relationship(
        back_populates="diet_plan",
        cascade="all, delete-orphan",
        order_by="Meal.sort_order",
    )


class Meal(Base):
    __tablename__ = "meals"

    id = uuid_pk()
    gym_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("gyms.id"), nullable=False, index=True)
    diet_plan_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("diet_plans.id"), nullable=False, index=True)
    slot: Mapped[str] = mapped_column(String(24), nullable=False)  # breakfast | lunch | snack | dinner
    items_text: Mapped[str] = mapped_column(String(300), nullable=False)
    kcal: Mapped[int] = mapped_column(Integer, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    diet_plan: Mapped["DietPlan"] = relationship(back_populates="meals")
