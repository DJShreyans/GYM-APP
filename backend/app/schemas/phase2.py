import uuid
from datetime import date, datetime
from pydantic import BaseModel, Field


from app.schemas.phase3 import ExpiredScanAlertOut


class TodayAttendanceRowOut(BaseModel):
    id: uuid.UUID
    member_id: uuid.UUID
    member_number: int
    member_name: str
    checked_in_at: datetime
    time_display: str
    batch: str  # morning | evening
    source: str  # qr | manual
    marked_by_name: str | None = None
    has_personal_trainer: bool


class TodayAttendanceOut(BaseModel):
    date_ist: date
    date_display: str
    opening_time_display: str
    total_count: int
    morning_count: int
    evening_count: int
    rows: list[TodayAttendanceRowOut]
    expired_alerts: list[ExpiredScanAlertOut] = []


class ManualAttendanceIn(BaseModel):
    member_id: uuid.UUID
    batch_override: str | None = Field(default=None, pattern=r"^(morning|evening)$")


class MemberSearchItemOut(BaseModel):
    member_id: uuid.UUID
    member_number: int
    full_name: str
    phone_e164: str
    phone_masked: str
    goal: str | None
    has_personal_trainer: bool
    status_code: str  # active | expiring_soon | expired | none
    status_label: str
    current_plan_name: str | None
    current_start_date: date | None
    current_end_date: date | None
    active_membership_id: uuid.UUID | None
    pending_paise: int
    pending_display: str
    next_start_date: date  # computed early vs lapsed start date


class WalkInMemberCreateIn(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    phone: str = Field(..., min_length=10, max_length=20)
    goal: str | None = Field(default=None, pattern=r"^(fat_loss|muscle_gain|fitness)$")
    has_personal_trainer: bool = False
    whatsapp_opt_in: bool = True


class FeePaymentCreateIn(BaseModel):
    member_id: uuid.UUID
    plan_id: uuid.UUID | None = None
    membership_id: uuid.UUID | None = None  # set when paying dues on an existing membership
    amount_paise: int = Field(..., gt=0)
    mode: str = Field(..., pattern=r"^(cash|upi_counter)$")
    upi_confirmed: bool = False
    upi_ref: str | None = Field(default=None, max_length=120)
    idempotency_key: str = Field(..., min_length=8, max_length=120)


class PaymentRecordOut(BaseModel):
    id: uuid.UUID
    membership_id: uuid.UUID
    member_id: uuid.UUID
    member_number: int
    member_name: str
    plan_name: str
    amount_paise: int
    amount_display: str
    mode: str
    upi_ref: str | None
    is_reversal: bool
    reversed_payment_id: uuid.UUID | None
    reversal_reason: str | None
    already_reversed: bool
    recorded_by_name: str | None
    paid_at: datetime
    paid_date_ist: date
    pending_paise: int
    pending_display: str
    whatsapp_receipt_url: str | None = None
    deduplicated: bool = False


class PaymentReverseIn(BaseModel):
    reason: str = Field(..., min_length=3, max_length=255)


class RenewalItemOut(BaseModel):
    member_id: uuid.UUID
    member_number: int
    full_name: str
    phone_e164: str
    phone_masked: str
    membership_id: uuid.UUID
    plan_name: str
    end_date: date
    days_left: int  # 0..6 for upcoming, <0 for lapsed
    pill_label: str
    pill_tone: str  # danger | warning | warning_amber | neutral
    reminded_today: bool
    whatsapp_opt_in: bool


class RenewalListOut(BaseModel):
    tab: str
    upcoming_count: int
    lapsed_count: int
    items: list[RenewalItemOut]


class ReminderSendOut(BaseModel):
    member_id: uuid.UUID
    member_name: str
    sent: bool
    already_reminded_today: bool
    message_preview: str
    whatsapp_url: str | None


class OwnerMemberRowOut(BaseModel):
    member_id: uuid.UUID
    member_number: int
    full_name: str
    phone_e164: str
    goal: str | None
    status_label: str
    status_tone: str
    plan_name: str | None
    end_date: date | None
    pending_paise: int
    pending_display: str
    trainer_name: str | None


class OwnerFeesLedgerOut(BaseModel):
    total_collected_paise: int
    total_collected_display: str
    total_pending_paise: int
    total_pending_display: str
    payments: list[PaymentRecordOut]
    pending_members: list[MemberSearchItemOut]


class CsvPreviewRowOut(BaseModel):
    row_number: int
    full_name: str
    phone_raw: str
    phone_e164: str | None
    member_number: int | None
    plan_name: str | None
    start_date: date | None
    end_date: date | None
    paid_paise: int
    pending_paise: int
    valid: bool
    errors: list[str]
    warnings: list[str]


class CsvPreviewOut(BaseModel):
    total_rows: int
    valid_rows: int
    invalid_rows: int
    rows: list[CsvPreviewRowOut]


class CsvCommitIn(BaseModel):
    csv_text: str = Field(..., min_length=1)


class CsvCommitOut(BaseModel):
    imported_members: int
    imported_memberships: int
    skipped_rows: int
