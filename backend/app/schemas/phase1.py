import uuid
from datetime import time
from pydantic import BaseModel, Field


class RoleOption(BaseModel):
    code: str
    label: str


class PlanPublicOut(BaseModel):
    id: uuid.UUID
    name: str
    duration_months: int
    price_paise: int
    price_display: str
    includes_text: str
    badge_text: str | None
    includes_diet_plan: bool
    includes_trainer_support: bool
    includes_qr_entry: bool
    is_default_selected: bool


class GymPublicOut(BaseModel):
    id: uuid.UUID
    name: str
    logo_url: str | None
    accent_color: str
    opening_time: time
    demo_mode: bool
    plans: list[PlanPublicOut]


class OtpRequestIn(BaseModel):
    phone: str = Field(..., min_length=10, max_length=20)
    full_name: str | None = Field(default=None, max_length=120)


class OtpRequestOut(BaseModel):
    message: str
    expires_in_seconds: int
    resend_after_seconds: int
    demo_otp_hint: str | None = None


class OtpVerifyIn(BaseModel):
    phone: str = Field(..., min_length=10, max_length=20)
    otp: str = Field(..., min_length=4, max_length=4, pattern=r"^\d{4}$")
    full_name: str | None = Field(default=None, max_length=120)


class UserSummaryOut(BaseModel):
    id: uuid.UUID
    gym_id: uuid.UUID
    phone_e164: str
    full_name: str
    active_role: str
    active_role_label: str
    assigned_roles: list[RoleOption]


class OtpVerifyOut(BaseModel):
    status: str  # "authenticated" | "select_role"
    user: UserSummaryOut | None = None
    role_selection_token: str | None = None
    available_roles: list[RoleOption] = []


class SelectRoleIn(BaseModel):
    role_selection_token: str
    role: str


class GymSettingsOut(BaseModel):
    id: uuid.UUID
    name: str
    logo_url: str | None
    accent_color: str
    opening_time: time
    weekly_off_weekday: int | None
    morning_cutoff_time: time
    latitude: float | None
    longitude: float | None
    checkin_radius_m: int
    gate_qr_token: str
    gate_qr_svg_data_url: str


class GymSettingsUpdateIn(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    logo_url: str | None = Field(default=None, max_length=500)
    accent_color: str | None = Field(default=None, pattern=r"^#[0-9A-Fa-f]{6}$")
    opening_time: time | None = None
    weekly_off_weekday: int | None = Field(default=None, ge=0, le=6)
    clear_weekly_off: bool = False
    morning_cutoff_time: time | None = None
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    checkin_radius_m: int | None = Field(default=None, ge=20, le=2000)


class PlanAdminOut(BaseModel):
    id: uuid.UUID
    name: str
    duration_months: int
    price_paise: int
    price_display: str
    includes_text: str
    badge_text: str | None
    includes_diet_plan: bool
    includes_trainer_support: bool
    includes_qr_entry: bool
    is_default_selected: bool
    is_active: bool
    sort_order: int


class PlanCreateIn(BaseModel):
    name: str = Field(..., min_length=2, max_length=80)
    duration_months: int = Field(..., ge=1, le=36)
    price_paise: int = Field(..., gt=0)
    includes_text: str = Field(..., min_length=2, max_length=200)
    badge_text: str | None = Field(default=None, max_length=40)
    includes_diet_plan: bool = False
    includes_trainer_support: bool = False
    includes_qr_entry: bool = True
    is_default_selected: bool = False


class PlanUpdateIn(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=80)
    duration_months: int | None = Field(default=None, ge=1, le=36)
    price_paise: int | None = Field(default=None, gt=0)
    includes_text: str | None = Field(default=None, min_length=2, max_length=200)
    badge_text: str | None = Field(default=None, max_length=40)
    includes_diet_plan: bool | None = None
    includes_trainer_support: bool | None = None
    includes_qr_entry: bool | None = None
    is_default_selected: bool | None = None
    is_active: bool | None = None


class StaffOut(BaseModel):
    id: uuid.UUID
    phone_e164: str
    full_name: str
    is_active: bool
    roles: list[RoleOption]


class StaffCreateIn(BaseModel):
    phone: str = Field(..., min_length=10, max_length=20)
    full_name: str = Field(..., min_length=2, max_length=120)
    roles: list[str] = Field(..., min_length=1)


class StaffUpdateIn(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    is_active: bool | None = None
    roles: list[str] | None = Field(default=None, min_length=1)


class TrainerMemberAssignIn(BaseModel):
    trainer_user_id: uuid.UUID
    member_id: uuid.UUID


class TrainerAssignmentOut(BaseModel):
    member_id: uuid.UUID
    member_number: int
    member_name: str
    trainer_user_id: uuid.UUID | None
    trainer_name: str | None


class SettingsBundleOut(BaseModel):
    gym: GymSettingsOut
    plans: list[PlanAdminOut]
    staff: list[StaffOut]
    trainer_assignments: list[TrainerAssignmentOut]
