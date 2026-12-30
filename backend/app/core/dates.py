from calendar import monthrange
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")


def ist_now() -> datetime:
    """Return current timezone-aware datetime in Asia/Kolkata."""
    return datetime.now(IST)


def ist_today() -> date:
    """Return current calendar date in Asia/Kolkata."""
    return ist_now().date()


def to_ist_date(dt: datetime) -> date:
    """Convert any datetime (aware or naive-assumed-UTC) to an IST calendar date."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=ZoneInfo("UTC"))
    return dt.astimezone(IST).date()


def add_months_clamped(start_date: date, months: int) -> date:
    """Add N calendar months to start_date, clamping to the target month's last day if needed."""
    if months < 1:
        raise ValueError("months must be >= 1")
    total_months = (start_date.year * 12 + (start_date.month - 1)) + months
    target_year = total_months // 12
    target_month = (total_months % 12) + 1
    last_day = monthrange(target_year, target_month)[1]
    target_day = min(start_date.day, last_day)
    return date(target_year, target_month, target_day)


def compute_validity_end_date(start_date: date, duration_months: int) -> date:
    """Compute inclusive end date: same date N months later (clamped to month end), minus 1 day.

    Examples:
    - 2026-11-03 + 3 months -> 2027-02-02
    - 2024-01-31 + 1 month  -> 2024-02-28 (leap year: 2024-02-29 - 1 day)
    - 2025-01-31 + 1 month  -> 2025-02-27 (non-leap year: 2025-02-28 - 1 day)
    """
    return add_months_clamped(start_date, duration_months) - timedelta(days=1)


def compute_renewal_start_date(current_end_date: date | None, payment_date: date) -> date:
    """Early renewal starts the day after current end date; lapsed renewal starts on payment date."""
    if current_end_date is not None and current_end_date >= payment_date:
        return current_end_date + timedelta(days=1)
    return payment_date


def compute_batch(dt: datetime, cutoff_time: time = time(12, 0)) -> str:
    """Return 'morning' before cutoff_time in IST, else 'evening'."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=ZoneInfo("UTC"))
    local_time = dt.astimezone(IST).time()
    return "morning" if local_time < cutoff_time else "evening"


def compute_streak(
    attended_dates: set[date],
    today: date,
    weekly_off_weekday: int | None = 6,
) -> int:
    """Count consecutive attended days up to today, skipping the configured weekly off day.

    If the member has not yet attended today, walk back from yesterday (or the most recent
    non-off day) so an active streak is preserved until the day ends.
    """
    if not attended_dates:
        return 0

    cursor = today
    if cursor not in attended_dates:
        # Step back past today (and any consecutive weekly off days) to check active streak
        cursor -= timedelta(days=1)
        while weekly_off_weekday is not None and cursor.weekday() == weekly_off_weekday:
            cursor -= timedelta(days=1)
        if cursor not in attended_dates:
            return 0

    streak = 0
    while True:
        if weekly_off_weekday is not None and cursor.weekday() == weekly_off_weekday:
            if cursor in attended_dates:
                streak += 1
            cursor -= timedelta(days=1)
            continue
        if cursor in attended_dates:
            streak += 1
            cursor -= timedelta(days=1)
        else:
            break
    return streak


def is_gayab(
    active_start_date: date | None,
    active_end_date: date | None,
    last_attended_date: date | None,
    today: date,
    threshold_days: int = 7,
) -> bool:
    """A member is gayab if they have an active plan covering today and 7+ days without attendance."""
    if active_start_date is None or active_end_date is None:
        return False
    if not (active_start_date <= today <= active_end_date):
        return False
    anchor = last_attended_date if last_attended_date is not None else active_start_date
    return (today - anchor).days >= threshold_days
