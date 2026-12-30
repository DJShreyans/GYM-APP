from datetime import date, datetime, time
from zoneinfo import ZoneInfo

import pytest

from app.core.dates import (
    IST,
    compute_batch,
    compute_renewal_start_date,
    compute_streak,
    compute_validity_end_date,
    is_gayab,
)
from app.core.money import compute_pending_paise, format_inr, paise_from_rupees


def test_validity_standard_3_months():
    assert compute_validity_end_date(date(2026, 11, 3), 3) == date(2027, 2, 2)


def test_validity_month_end_non_leap_year():
    # Jan 31 + 1 month -> Feb 28 - 1 day = Feb 27
    assert compute_validity_end_date(date(2025, 1, 31), 1) == date(2025, 2, 27)
    # Jan 30 + 1 month -> Feb 28 - 1 day = Feb 27
    assert compute_validity_end_date(date(2025, 1, 30), 1) == date(2025, 2, 27)
    # Feb 1 + 1 month -> Mar 1 - 1 day = Feb 28
    assert compute_validity_end_date(date(2025, 2, 1), 1) == date(2025, 2, 28)
    # Mar 31 + 1 month -> Apr 30 - 1 day = Apr 29
    assert compute_validity_end_date(date(2026, 3, 31), 1) == date(2026, 4, 29)
    # Aug 31 + 3 months -> Nov 30 - 1 day = Nov 29
    assert compute_validity_end_date(date(2026, 8, 31), 3) == date(2026, 11, 29)


def test_validity_leap_year_feb_29():
    # Leap year 2024: Jan 31 + 1 month -> Feb 29 - 1 day = Feb 28
    assert compute_validity_end_date(date(2024, 1, 31), 1) == date(2024, 2, 28)
    # Feb 1, 2024 + 1 month -> Mar 1 - 1 day = Feb 29
    assert compute_validity_end_date(date(2024, 2, 1), 1) == date(2024, 2, 29)
    # Feb 29, 2024 + 12 months -> Feb 28, 2025 - 1 day = Feb 27, 2025
    assert compute_validity_end_date(date(2024, 2, 29), 12) == date(2025, 2, 27)
    # Feb 29, 2024 + 48 months (leap -> leap) -> Feb 29, 2028 - 1 day = Feb 28, 2028
    assert compute_validity_end_date(date(2024, 2, 29), 48) == date(2028, 2, 28)
    # Nov 30, 2023 + 3 months -> Feb 29, 2024 - 1 day = Feb 28, 2024
    assert compute_validity_end_date(date(2023, 11, 30), 3) == date(2024, 2, 28)


def test_renewal_start_date_early_vs_lapsed():
    # Early renewal (current end is today or future) -> day after current end
    assert compute_renewal_start_date(date(2026, 12, 31), date(2026, 12, 30)) == date(2027, 1, 1)
    assert compute_renewal_start_date(date(2026, 12, 30), date(2026, 12, 30)) == date(2026, 12, 31)
    # Lapsed renewal -> starts on payment date
    assert compute_renewal_start_date(date(2026, 12, 29), date(2026, 12, 30)) == date(2026, 12, 30)
    assert compute_renewal_start_date(None, date(2026, 12, 30)) == date(2026, 12, 30)


def test_batch_cutoff_in_ist():
    morning_utc = datetime(2026, 12, 30, 6, 29, tzinfo=ZoneInfo("UTC"))  # 11:59 IST
    noon_utc = datetime(2026, 12, 30, 6, 30, tzinfo=ZoneInfo("UTC"))     # 12:00 IST
    assert compute_batch(morning_utc, time(12, 0)) == "morning"
    assert compute_batch(noon_utc, time(12, 0)) == "evening"


def test_streak_skips_weekly_off_sunday():
    # 2026-12-30 is Wednesday; Sunday was 2026-12-27 (weekday == 6)
    attended = {
        date(2026, 12, 25),
        date(2026, 12, 26),
        # Dec 27 skipped (Sunday)
        date(2026, 12, 28),
        date(2026, 12, 29),
        date(2026, 12, 30),
    }
    assert compute_streak(attended, date(2026, 12, 30), weekly_off_weekday=6) == 5
    # Before checking in today, active streak up to yesterday still counts
    attended_no_today = attended - {date(2026, 12, 30)}
    assert compute_streak(attended_no_today, date(2026, 12, 30), weekly_off_weekday=6) == 4


def test_gayab_logic():
    today = date(2026, 12, 30)
    # Active plan, never attended, started 7 days ago -> gayab
    assert is_gayab(date(2026, 12, 23), date(2027, 1, 22), None, today) is True
    # Started 6 days ago -> not gayab yet
    assert is_gayab(date(2026, 12, 24), date(2027, 1, 23), None, today) is False
    # Attended 6 days ago -> not gayab; 7 days ago -> gayab
    assert is_gayab(date(2026, 12, 1), date(2027, 1, 1), date(2026, 12, 24), today) is False
    assert is_gayab(date(2026, 12, 1), date(2027, 1, 1), date(2026, 12, 23), today) is True
    # Expired plan -> not gayab
    assert is_gayab(date(2026, 11, 1), date(2026, 12, 29), date(2026, 12, 10), today) is False


def test_money_indian_digit_grouping():
    assert format_inr(paise_from_rupees(500)) == "₹500"
    assert format_inr(paise_from_rupees(1500)) == "₹1,500"
    assert format_inr(paise_from_rupees(12999)) == "₹12,999"
    assert format_inr(paise_from_rupees(129999)) == "₹1,29,999"
    assert format_inr(12345650) == "₹1,23,456.50"
    assert format_inr(-50000) == "-₹500"
    assert compute_pending_paise(399900, 150000) == 249900
    assert compute_pending_paise(399900, 450000) == 0
