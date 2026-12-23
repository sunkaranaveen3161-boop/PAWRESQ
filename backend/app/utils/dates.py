"""Local dates and times. Users are in one time zone (APP_UTC_OFFSET_MINUTES, India by default);
the database stores naive UTC."""
from datetime import date, datetime, time, timedelta

from app.core.config import get_settings
from app.database.base import utcnow


def _offset() -> timedelta:
    return timedelta(minutes=get_settings().APP_UTC_OFFSET_MINUTES)


def local_today() -> date:
    return (utcnow() + _offset()).date()


def local_to_utc(d: date, hour: int) -> datetime:
    """Naive UTC datetime for `hour`:00 local time on day `d`."""
    return datetime.combine(d, time(hour)) - _offset()
