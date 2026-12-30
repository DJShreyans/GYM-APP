import uuid
from datetime import date, datetime
from pydantic import BaseModel, Field


class MemberMembershipSummaryOut(BaseModel):
    membership_id: uuid.UUID
    plan_name: str
    start_date: date
    end_date: date
    days_left: int
    status: str  # active | expiring_soon | expired
    price_paise: int
    paid_paise: int
    pending_paise: int
    pending_display: str


class MemberHomeOut(BaseModel):
    member_id: uuid.UUID
    member_number: int
    full_name: str
    phone_e164: str
    goal: str | None
    has_active_plan: bool
    active_membership: MemberMembershipSummaryOut | None
    streak_days: int
    attended_today: bool
    next_start_date: date


class JoiningOrderIn(BaseModel):
    plan_id: uuid.UUID
    full_name: str | None = Field(default=None, min_length=2, max_length=120)


class JoiningOrderOut(BaseModel):
    order_id: str
    membership_id: uuid.UUID
    plan_name: str
    start_date: date
    end_date: date
    amount_paise: int
    amount_display: str
    provider: str
    status: str  # pending_payment


class JoiningOrderStatusOut(BaseModel):
    order_id: str
    membership_id: uuid.UUID
    membership_status: str  # pending_payment | active | payment_failed | cancelled
    payment_recorded: bool
    welcome_message: str | None = None


class MockGatewaySimulateIn(BaseModel):
    order_id: str
    outcome: str = Field(..., pattern=r"^(paid|failed|cancelled)$")


class QrScanIn(BaseModel):
    qr_token: str = Field(..., min_length=4, max_length=128)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    location_denied: bool = False


class WeekDayBoxOut(BaseModel):
    label: str  # M, T, W, T, F, S, S
    date_ist: date
    attended: bool
    is_today: bool
    is_weekly_off: bool


class StreakOut(BaseModel):
    streak_days: int
    attended_today: bool
    today_time_display: str | None = None
    today_batch: str | None = None
    week_boxes: list[WeekDayBoxOut]


class QrScanOut(BaseModel):
    outcome: str  # checked_in | already_checked_in | expired | location_required | out_of_range | invalid_qr
    message: str
    time_display: str | None = None
    batch: str | None = None
    distance_meters: int | None = None
    streak: StreakOut


class WorkoutItemOut(BaseModel):
    id: uuid.UUID
    exercise_name: str
    sets: int
    reps: int | None
    duration_seconds: int | None
    prescription_display: str
    completed_today: bool
    is_current: bool


class WorkoutTodayOut(BaseModel):
    has_plan: bool
    muscle_group: str | None = None
    trainer_name: str | None = None
    completed_count: int = 0
    total_count: int = 0
    items: list[WorkoutItemOut] = []


class MemberPaymentItemOut(BaseModel):
    id: uuid.UUID
    plan_name: str
    amount_paise: int
    amount_display: str
    mode: str
    is_reversal: bool
    paid_date_ist: date


class MemberDietMealOut(BaseModel):
    slot: str
    items_text: str
    kcal: int


class MemberDietSummaryOut(BaseModel):
    has_diet: bool
    trainer_name: str | None = None
    target_kcal: int | None = None
    computed_kcal: int = 0
    protein_g: int = 0
    carbs_g: int = 0
    fat_g: int = 0
    meals: list[MemberDietMealOut] = []


class MemberProfileOut(BaseModel):
    member_id: uuid.UUID
    member_number: int
    full_name: str
    phone_e164: str
    goal: str | None
    payments: list[MemberPaymentItemOut]
    diet: MemberDietSummaryOut


class ExpiredScanAlertOut(BaseModel):
    id: uuid.UUID
    member_id: uuid.UUID
    member_number: int
    member_name: str
    time_display: str
    scanned_at: datetime
