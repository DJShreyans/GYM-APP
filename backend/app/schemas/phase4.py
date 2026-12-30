import uuid
from datetime import date, datetime
from pydantic import BaseModel, Field


class TrainerWeekBoxOut(BaseModel):
    label: str
    date_ist: date
    attended: bool


class TrainerMemberListItemOut(BaseModel):
    id: uuid.UUID
    member_number: int
    full_name: str
    goal: str | None
    goal_label: str
    attended_today: bool
    week_boxes: list[TrainerWeekBoxOut]
    latest_weight_kg: float | None = None
    weight_delta_kg: float | None = None
    weight_delta_display: str | None = None
    weight_delta_tone: str = "neutral"  # success | warning | danger | info | neutral


class TrainerMembersOut(BaseModel):
    assigned_count: int
    attended_today_count: int
    members: list[TrainerMemberListItemOut]


class WeightLogOut(BaseModel):
    id: uuid.UUID
    weight_kg: float
    recorded_at: datetime
    date_display: str


class WeightLogCreateIn(BaseModel):
    weight_kg: float = Field(..., ge=20, le=300)


class ExerciseOut(BaseModel):
    id: uuid.UUID
    name: str
    muscle_group: str
    default_unit: str


class TrainerWorkoutItemIn(BaseModel):
    exercise_id: uuid.UUID | None = None
    exercise_name: str = Field(..., min_length=2, max_length=120)
    sets: int = Field(..., ge=1, le=20)
    reps: int | None = Field(default=None, ge=1, le=200)
    duration_seconds: int | None = Field(default=None, ge=5, le=3600)


class TrainerWorkoutSaveIn(BaseModel):
    muscle_group: str = Field(..., min_length=2, max_length=80)
    items: list[TrainerWorkoutItemIn] = Field(..., min_length=1, max_length=25)


class TrainerWorkoutItemOut(BaseModel):
    id: uuid.UUID
    exercise_name: str
    sets: int
    reps: int | None
    duration_seconds: int | None
    prescription_display: str


class TrainerWorkoutPlanOut(BaseModel):
    has_plan: bool
    muscle_group: str | None = None
    items: list[TrainerWorkoutItemOut] = []


class TrainerMealIn(BaseModel):
    slot: str = Field(..., pattern=r"^(breakfast|lunch|snack|dinner)$")
    items_text: str = Field(..., min_length=1, max_length=300)
    kcal: int = Field(..., ge=0, le=5000)


class TrainerDietSaveIn(BaseModel):
    target_kcal: int | None = Field(default=None, ge=500, le=8000)
    protein_g: int = Field(..., ge=0, le=500)
    carbs_g: int = Field(..., ge=0, le=1000)
    fat_g: int = Field(..., ge=0, le=400)
    meals: list[TrainerMealIn] = Field(..., min_length=1, max_length=4)


class TrainerMealOut(BaseModel):
    slot: str
    items_text: str
    kcal: int


class TrainerDietPlanOut(BaseModel):
    has_diet: bool
    target_kcal: int | None = None
    computed_kcal: int = 0
    protein_g: int = 0
    carbs_g: int = 0
    fat_g: int = 0
    sent_to_member_at: datetime | None = None
    meals: list[TrainerMealOut] = []


class TrainerMemberDetailOut(BaseModel):
    id: uuid.UUID
    member_number: int
    full_name: str
    goal: str | None
    goal_label: str
    attended_today: bool
    week_boxes: list[TrainerWeekBoxOut]
    latest_weight_kg: float | None = None
    weight_delta_kg: float | None = None
    weight_delta_display: str | None = None
    weight_delta_tone: str = "neutral"
    weight_logs: list[WeightLogOut]
    workout: TrainerWorkoutPlanOut
    diet: TrainerDietPlanOut
