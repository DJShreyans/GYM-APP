def paise_from_rupees(rupees: int | float) -> int:
    """Convert a rupee amount to integer paise cleanly."""
    return int(round(rupees * 100))


def compute_pending_paise(price_paise: int, net_paid_paise: int) -> int:
    """Return pending dues in paise (clamped at 0 if overpaid)."""
    return max(0, price_paise - net_paid_paise)


def _group_indian_digits(digits: str) -> str:
    """Format an integer digit string with Indian comma grouping (e.g. 129999 -> 1,29,999)."""
    if len(digits) <= 3:
        return digits
    last_three = digits[-3:]
    rest = digits[:-3]
    groups: list[str] = []
    while len(rest) > 2:
        groups.append(rest[-2:])
        rest = rest[:-2]
    if rest:
        groups.append(rest)
    groups.reverse()
    return ",".join(groups) + "," + last_three


def format_inr(paise: int, include_symbol: bool = True) -> str:
    """Format integer paise as Indian Rupees with Indian digit grouping.

    Omits '.00' for exact rupee amounts; shows 2 decimal places when paise != 0.
    """
    sign = "-" if paise < 0 else ""
    abs_paise = abs(paise)
    rupees, rem = divmod(abs_paise, 100)
    grouped = _group_indian_digits(str(rupees))
    prefix = "₹" if include_symbol else ""
    if rem == 0:
        return f"{sign}{prefix}{grouped}"
    return f"{sign}{prefix}{grouped}.{rem:02d}"
