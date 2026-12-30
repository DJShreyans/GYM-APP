import uuid
from datetime import date
from pydantic import BaseModel, Field


class WeekBarOut(BaseModel):
    label: str  # M, T, W, T, F, S, S
    date_ist: date
    count: int
    is_today: bool
    is_weekly_off: bool


class OwnerDailyReportOut(BaseModel):
    date_ist: date
    date_display: str
    total_fees_paise: int
    total_fees_display: str
    cash_paise: int
    cash_display: str
    upi_paise: int
    upi_display: str
    pending_paise: int
    pending_display: str
    aaj_aaye: int
    naye_member: int
    renewals: int
    week_bars: list[WeekBarOut]
    trend_caption: str


class GayabMemberOut(BaseModel):
    member_id: uuid.UUID
    member_number: int
    full_name: str
    phone_e164: str
    phone_masked: str
    plan_name: str
    end_date: date
    last_visit_date: date | None
    days_absent: int
    last_visit_label: str
    pill_label: str
    contacted_today: bool
    whatsapp_opt_in: bool


class GayabListOut(BaseModel):
    count: int
    default_message: str
    items: list[GayabMemberOut]


class GayabSendIn(BaseModel):
    message: str = Field(..., min_length=5, max_length=500)
    member_ids: list[uuid.UUID] | None = None


class GayabSendItemOut(BaseModel):
    member_id: uuid.UUID
    member_name: str
    phone_masked: str
    whatsapp_url: str | None
    already_contacted_today: bool


class GayabSendOut(BaseModel):
    logged_count: int
    items: list[GayabSendItemOut]
