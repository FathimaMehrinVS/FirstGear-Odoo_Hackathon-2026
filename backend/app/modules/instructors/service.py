from zoneinfo import ZoneInfo

from app.core.config import settings

LOCAL = ZoneInfo(settings.timezone)
SHIFTS = {"morning": (6, 13), "evening": (13, 20), "both": (6, 20)}


def on_shift(shift, start, end):
    start, end = start.astimezone(LOCAL), end.astimezone(LOCAL)
    lo, hi = SHIFTS[shift]
    midnight = start.replace(hour=0, minute=0, second=0, microsecond=0)
    return midnight.replace(hour=lo) <= start < end <= midnight.replace(hour=hi)
