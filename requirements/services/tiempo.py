"""Utilidades de fecha y hora en zona horaria de Colombia (America/Bogota)."""
from datetime import datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
except ImportError:  # pragma: no cover
    ZoneInfo = None  # type: ignore
    ZoneInfoNotFoundError = Exception  # type: ignore


def zona_bogota():
    if ZoneInfo is not None:
        try:
            return ZoneInfo("America/Bogota")
        except ZoneInfoNotFoundError:
            pass
    return timezone(timedelta(hours=-5))


def ahora_bogota() -> datetime:
    return datetime.now(zona_bogota())


def fecha_hoy_bogota() -> str:
    return ahora_bogota().strftime("%Y-%m-%d")
