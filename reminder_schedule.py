"""Calendar recurrence using the saved wall-clock time in an IANA zone."""
import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

DAYS = {"daily": 1, "weekly": 7}
WALL_MINUTE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}")
ZONE_NAME = re.compile(r"UTC|[A-Z][A-Za-z0-9_+-]*(?:/[A-Za-z0-9_+-]+)+")


def as_utc(wall, zone):
    # fold=0 picks the earlier instant in a fold. In a gap the pre-transition
    # offset moves the wall time forward by the length of the gap.
    return wall.replace(tzinfo=zone, fold=0).astimezone(timezone.utc)


def first_occurrence(schedule):
    if not isinstance(schedule, dict) or set(schedule) != {"frequency", "zone", "anchor"}:
        raise ValueError("Indica la frecuencia, la zona IANA y la primera fecha local.")
    frequency, name, anchor = (schedule[key] for key in ("frequency", "zone", "anchor"))
    if not isinstance(frequency, str) or frequency not in DAYS:
        raise ValueError("El recordatorio puede repetirse a diario o cada semana.")
    if not isinstance(name, str) or len(name) > 100 or not ZONE_NAME.fullmatch(name):
        raise ValueError("Usa una zona IANA, por ejemplo America/Bogota o UTC.")
    if not isinstance(anchor, str) or not WALL_MINUTE.fullmatch(anchor):
        raise ValueError("Usa una fecha y hora local válidas.")
    wall = datetime.fromisoformat(anchor)
    if not 2 <= wall.year <= 9998:
        raise ValueError("La fecha queda fuera del intervalo admitido.")
    try:
        zone = ZoneInfo(name)
    except ZoneInfoNotFoundError:
        raise ValueError("Zona IANA no disponible. Revisa el nombre y los datos horarios del servidor.") from None
    return as_utc(wall, zone)


def next_occurrence(schedule, now):
    """Advance directly by calendar arithmetic, regardless of missed cycles."""
    zone = ZoneInfo(schedule["zone"])
    anchor = datetime.fromisoformat(schedule["anchor"])
    step = DAYS[schedule["frequency"]]
    days_since_anchor = (now.astimezone(zone).date() - anchor.date()).days
    cycle = max(0, days_since_anchor // step)
    wall = anchor + timedelta(days=cycle * step)
    if cycle:
        # A late-day gap can shift the preceding calendar occurrence past midnight.
        previous = as_utc(wall - timedelta(days=step), zone)
        if previous > now:
            return previous
    candidate = as_utc(wall, zone)
    if candidate <= now:
        candidate = as_utc(wall + timedelta(days=step), zone)
    return candidate
