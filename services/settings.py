"""Lectura y actualización transaccional de la configuración del sistema."""

from __future__ import annotations

from dataclasses import dataclass
import math
from numbers import Integral
from pathlib import Path
from typing import Any
import sqlite3

from database.connection import connection_scope
from database import repositories
from database.schema import DEFAULT_SETTINGS
from services.exceptions import ValidationError

DEFAULT_ALERT_THRESHOLD = float(DEFAULT_SETTINGS["alert_threshold"])
DEFAULT_TIME_BAND_DURATION_MINUTES = int(
    DEFAULT_SETTINGS["time_band_duration_minutes"]
)
FIXED_INTERVAL_MINUTES = int(DEFAULT_SETTINGS["interval_minutes"])


@dataclass(frozen=True)
class SystemSettings:
    interval_minutes: int
    time_band_duration_minutes: int
    alert_threshold: float


def validate_time_band_duration(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, Integral):
        raise ValidationError("La duración de franja debe ser un entero de minutos.")
    duration = int(value)
    if duration <= 0 or duration % FIXED_INTERVAL_MINUTES or 1440 % duration:
        raise ValidationError(
            "La duración de franja debe ser positiva, múltiplo de 15 "
            "y divisor de 1440 minutos."
        )
    return duration


def validate_alert_threshold(value: Any) -> float:
    if isinstance(value, bool):
        raise ValidationError("El umbral debe ser un número entre 0 y 1, excluyendo 0.")
    try:
        threshold = float(value)
    except (TypeError, ValueError, OverflowError) as error:
        raise ValidationError("El umbral debe ser un número entre 0 y 1, excluyendo 0.") from error
    if not math.isfinite(threshold) or not 0 < threshold <= 1:
        raise ValidationError("El umbral debe cumplir 0 < u ≤ 1.")
    return threshold


def _settings_from_values(values: dict[str, str]) -> SystemSettings:
    defaults = DEFAULT_SETTINGS
    try:
        interval = int(values.get("interval_minutes", defaults["interval_minutes"]))
        duration = validate_time_band_duration(
            int(values.get("time_band_duration_minutes", defaults["time_band_duration_minutes"]))
        )
        threshold = validate_alert_threshold(
            values.get("alert_threshold", defaults["alert_threshold"])
        )
    except (TypeError, ValueError) as error:
        raise ValidationError(f"La configuración guardada no es válida: {error}") from error
    if interval != FIXED_INTERVAL_MINUTES:
        raise ValidationError("El intervalo del modelo debe permanecer en 15 minutos.")
    return SystemSettings(interval, duration, threshold)


def get_settings(database_path: str | Path | None = None) -> SystemSettings:
    with connection_scope(database_path) as connection:
        return get_settings_from_connection(connection)


def get_settings_from_connection(connection: sqlite3.Connection) -> SystemSettings:
    """Lee ajustes usando una conexión/transaction ya abierta por otro servicio."""
    return _settings_from_values(repositories.get_settings(connection))


def update_settings(
    *,
    time_band_duration_minutes: int | None = None,
    alert_threshold: float | None = None,
    database_path: str | Path | None = None,
) -> SystemSettings:
    """Actualiza ajustes y recalcula franjas previas si cambia su duración."""
    with connection_scope(database_path) as connection:
        current_values = repositories.get_settings(connection)
        current = _settings_from_values(current_values)
        new_duration = (
            current.time_band_duration_minutes
            if time_band_duration_minutes is None
            else validate_time_band_duration(time_band_duration_minutes)
        )
        new_threshold = (
            current.alert_threshold
            if alert_threshold is None
            else validate_alert_threshold(alert_threshold)
        )

        if new_duration != current.time_band_duration_minutes:
            bands: list[tuple[str, int]] = []
            for row in repositories.list_measurement_interval_starts(connection):
                interval_start = str(row["interval_start"])
                hour, minute = (int(part) for part in interval_start.split(":"))
                absolute_minute = hour * 60 + minute
                band_minute = (absolute_minute // new_duration) * new_duration
                band_start = f"{band_minute // 60:02d}:{band_minute % 60:02d}"
                bands.append((band_start, int(row["measurement_id"])))
            repositories.update_measurement_bands(connection, bands)

        repositories.set_settings(
            connection,
            {
                "time_band_duration_minutes": str(new_duration),
                "alert_threshold": repr(new_threshold),
            },
        )

    return SystemSettings(FIXED_INTERVAL_MINUTES, new_duration, new_threshold)
