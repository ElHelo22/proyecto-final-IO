"""Servicios de administración de tramos y mediciones de congestión."""

from __future__ import annotations

from datetime import date, datetime, time
import math
import sqlite3
from numbers import Integral
from pathlib import Path
from typing import Any

from core.markov import classify_state
from core.validation import validate_state
from database import repositories
from database.connection import connection_scope
from services.exceptions import (
    DuplicateMeasurementError,
    NotFoundError,
    ValidationError,
)
from services.settings import (
    FIXED_INTERVAL_MINUTES,
    get_settings_from_connection,
)

ALLOWED_DATA_ORIGINS = {"sintetico", "real_anonimizado"}
MEASUREMENT_FIELDS = {
    "segment_id",
    "direction",
    "measurement_date",
    "interval_start",
    "travel_time_minutes",
    "data_origin",
}


def _required_text(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{label} es obligatorio.")
    return value.strip()


def _normalise_date(value: Any, label: str = "La fecha") -> str:
    try:
        if isinstance(value, datetime):
            parsed = value.date()
        elif isinstance(value, date):
            parsed = value
        elif isinstance(value, str):
            parsed = date.fromisoformat(value)
        else:
            raise TypeError
    except (TypeError, ValueError) as error:
        raise ValidationError(f"{label} debe tener formato YYYY-MM-DD.") from error
    return parsed.isoformat()


def _normalise_interval(value: Any) -> str:
    try:
        if isinstance(value, time):
            parsed = value
        elif isinstance(value, str):
            parsed = datetime.strptime(value, "%H:%M").time()
        else:
            raise TypeError
    except (TypeError, ValueError) as error:
        raise ValidationError("El inicio del intervalo debe tener formato HH:MM.") from error
    if parsed.second or parsed.microsecond or parsed.minute % FIXED_INTERVAL_MINUTES:
        raise ValidationError(
            "El inicio del intervalo debe alinearse a marcas de 15 minutos."
        )
    return f"{parsed.hour:02d}:{parsed.minute:02d}"


def _normalise_origin(value: Any) -> str:
    if not isinstance(value, str) or value not in ALLOWED_DATA_ORIGINS:
        raise ValidationError(
            "El origen debe ser 'sintetico' o 'real_anonimizado'."
        )
    return value


def _normalise_travel_time(value: Any) -> tuple[float, str]:
    if isinstance(value, bool):
        raise ValidationError("El tiempo de recorrido debe ser positivo.")
    try:
        duration = float(value)
    except (TypeError, ValueError, OverflowError) as error:
        raise ValidationError("El tiempo de recorrido debe ser numérico.") from error
    if not math.isfinite(duration) or duration <= 0:
        raise ValidationError("El tiempo de recorrido debe ser estrictamente positivo.")
    return duration, classify_state(duration)


def _band_start(interval_start: str, duration: int) -> str:
    hour, minute = (int(part) for part in interval_start.split(":"))
    absolute_minute = hour * 60 + minute
    band_minute = (absolute_minute // duration) * duration
    return f"{band_minute // 60:02d}:{band_minute % 60:02d}"


def _validate_record_values(
    values: dict[str, Any],
    band_duration_minutes: int,
) -> dict[str, Any]:
    segment_id = _required_text(values["segment_id"], "El identificador del tramo")
    direction = _required_text(values["direction"], "El sentido")
    measurement_date = _normalise_date(values["measurement_date"])
    interval_start = _normalise_interval(values["interval_start"])
    travel_time, state = _normalise_travel_time(values["travel_time_minutes"])
    origin = _normalise_origin(values["data_origin"])
    return {
        "segment_id": segment_id,
        "direction": direction,
        "measurement_date": measurement_date,
        "interval_start": interval_start,
        "time_band_start": _band_start(interval_start, band_duration_minutes),
        "travel_time_minutes": travel_time,
        "state": state,
        "data_origin": origin,
    }


def _measurement_id(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, Integral) or value <= 0:
        raise ValidationError("El identificador de medición debe ser un entero positivo.")
    return int(value)


def _from_row(row: sqlite3.Row | None, label: str) -> dict[str, Any]:
    if row is None:
        raise NotFoundError(f"No se encontró {label}.")
    return dict(row)


def _translate_measurement_integrity_error(error: sqlite3.IntegrityError) -> ValidationError:
    message = str(error)
    if "UNIQUE constraint failed: measurements" in message:
        return DuplicateMeasurementError(
            "Ya existe una medición para ese tramo, sentido, fecha e intervalo."
        )
    if "FOREIGN KEY constraint failed" in message:
        return ValidationError("El tramo indicado no existe.")
    return ValidationError(f"No se pudo guardar la medición: {message}")


def create_segment(
    segment_id: str,
    name: str,
    description: str = "",
    *,
    database_path: str | Path | None = None,
) -> dict[str, Any]:
    segment_id = _required_text(segment_id, "El identificador del tramo")
    name = _required_text(name, "El nombre del tramo")
    if not isinstance(description, str):
        raise ValidationError("La descripción debe ser texto.")
    try:
        with connection_scope(database_path) as connection:
            repositories.create_segment(connection, segment_id, name, description.strip())
            row = repositories.get_segment(connection, segment_id)
            return dict(row)
    except sqlite3.IntegrityError as error:
        if "UNIQUE constraint failed: segments.segment_id" in str(error):
            raise ValidationError(f"El tramo {segment_id!r} ya existe.") from error
        raise ValidationError(f"No se pudo guardar el tramo: {error}") from error


def get_segment(
    segment_id: str,
    *,
    database_path: str | Path | None = None,
) -> dict[str, Any]:
    with connection_scope(database_path) as connection:
        return _from_row(
            repositories.get_segment(connection, _required_text(segment_id, "El tramo")),
            f"el tramo {segment_id!r}",
        )


def list_segments(*, database_path: str | Path | None = None) -> list[dict[str, Any]]:
    with connection_scope(database_path) as connection:
        return [dict(row) for row in repositories.list_segments(connection)]


def update_segment(
    segment_id: str,
    *,
    name: str | None = None,
    description: str | None = None,
    database_path: str | Path | None = None,
) -> dict[str, Any]:
    segment_id = _required_text(segment_id, "El identificador del tramo")
    with connection_scope(database_path) as connection:
        current = repositories.get_segment(connection, segment_id)
        if current is None:
            raise NotFoundError(f"No se encontró el tramo {segment_id!r}.")
        new_name = current["name"] if name is None else _required_text(name, "El nombre")
        if description is None:
            new_description = current["description"]
        elif isinstance(description, str):
            new_description = description.strip()
        else:
            raise ValidationError("La descripción debe ser texto.")
        repositories.update_segment(connection, segment_id, new_name, new_description)
        return dict(repositories.get_segment(connection, segment_id))


def create_measurement(
    segment_id: str,
    direction: str,
    measurement_date: Any,
    interval_start: Any,
    travel_time_minutes: Any,
    *,
    data_origin: str,
    database_path: str | Path | None = None,
) -> dict[str, Any]:
    """Registra una medición y calcula franja y estado automáticamente."""
    try:
        with connection_scope(database_path) as connection:
            settings = get_settings_from_connection(connection)
            payload = _validate_record_values(
                {
                    "segment_id": segment_id,
                    "direction": direction,
                    "measurement_date": measurement_date,
                    "interval_start": interval_start,
                    "travel_time_minutes": travel_time_minutes,
                    "data_origin": data_origin,
                },
                settings.time_band_duration_minutes,
            )
            measurement_id = repositories.create_measurement(connection, payload)
            row = repositories.get_measurement(connection, measurement_id)
            return dict(row)
    except sqlite3.IntegrityError as error:
        raise _translate_measurement_integrity_error(error) from error


def get_measurement(
    measurement_id: int,
    *,
    database_path: str | Path | None = None,
) -> dict[str, Any]:
    validated_id = _measurement_id(measurement_id)
    with connection_scope(database_path) as connection:
        return _from_row(
            repositories.get_measurement(connection, validated_id),
            f"la medición {validated_id}",
        )


def list_measurements(
    *,
    segment_id: str | None = None,
    direction: str | None = None,
    measurement_date: Any = None,
    date_from: Any = None,
    date_to: Any = None,
    time_band_start: Any = None,
    state: str | None = None,
    data_origin: str | None = None,
    database_path: str | Path | None = None,
) -> list[dict[str, Any]]:
    filters: dict[str, Any] = {}
    if segment_id is not None:
        filters["segment_id"] = _required_text(segment_id, "El tramo")
    if direction is not None:
        filters["direction"] = _required_text(direction, "El sentido")
    if measurement_date is not None:
        filters["measurement_date"] = _normalise_date(measurement_date)
    if date_from is not None:
        filters["date_from"] = _normalise_date(date_from, "La fecha inicial")
    if date_to is not None:
        filters["date_to"] = _normalise_date(date_to, "La fecha final")
    if filters.get("date_from") and filters.get("date_to"):
        if filters["date_from"] > filters["date_to"]:
            raise ValidationError("La fecha inicial no puede superar la fecha final.")
    if time_band_start is not None:
        filters["time_band_start"] = _normalise_interval(time_band_start)
    if state is not None:
        filters["state"] = validate_state(state)
    if data_origin is not None:
        filters["data_origin"] = _normalise_origin(data_origin)

    with connection_scope(database_path) as connection:
        rows = repositories.list_measurements(connection, filters)
        return [dict(row) for row in rows]


def update_measurement(
    measurement_id: int,
    *,
    database_path: str | Path | None = None,
    **changes: Any,
) -> dict[str, Any]:
    """Edita campos permitidos y recalcula la clasificación automáticamente."""
    validated_id = _measurement_id(measurement_id)
    if not changes:
        raise ValidationError("Indique al menos un campo para actualizar.")
    unknown = set(changes) - MEASUREMENT_FIELDS
    if unknown:
        raise ValidationError(f"Campos no editables o desconocidos: {sorted(unknown)}.")

    try:
        with connection_scope(database_path) as connection:
            settings = get_settings_from_connection(connection)
            current = repositories.get_measurement(connection, validated_id)
            if current is None:
                raise NotFoundError(f"No se encontró la medición {validated_id}.")
            merged = dict(current)
            merged.update(changes)
            payload = _validate_record_values(merged, settings.time_band_duration_minutes)
            repositories.update_measurement(connection, validated_id, payload)
            return dict(repositories.get_measurement(connection, validated_id))
    except sqlite3.IntegrityError as error:
        raise _translate_measurement_integrity_error(error) from error


def delete_measurement(
    measurement_id: int,
    *,
    database_path: str | Path | None = None,
) -> None:
    validated_id = _measurement_id(measurement_id)
    with connection_scope(database_path) as connection:
        if repositories.delete_measurement(connection, validated_id) == 0:
            raise NotFoundError(f"No se encontró la medición {validated_id}.")
