"""Conteo y estimación de transiciones históricas válidas."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from math import floor
from numbers import Integral
from typing import Any, Iterable, Mapping, Sequence

import numpy as np

from core.markov import get_base_matrix
from core.validation import STATES, validate_state

MANDATORY_SCOPE_FIELDS = (
    "segment_id",
    "direction",
    "time_band_start",
)
ALLOWED_AGGREGATION_FIELDS = (
    "segment_id",
    "direction",
    "measurement_date",
    "time_band_start",
)
STATE_INDEX = {state: index for index, state in enumerate(STATES)}


@dataclass(frozen=True)
class TransitionEstimate:
    """Conteos, probabilidades parciales y procedencia de cada fila estimada."""

    counts: np.ndarray
    probabilities: np.ndarray
    matrix: np.ndarray | None
    row_origins: tuple[str, str, str]
    pending_rows: tuple[str, ...]


def _get_value(row: Any, field: str) -> Any:
    if isinstance(row, Mapping):
        if field not in row:
            raise ValueError(f"Falta el campo requerido {field!r} en una medición.")
        return row[field]
    try:
        return row[field]
    except (KeyError, IndexError, TypeError) as error:
        raise ValueError(f"Falta el campo requerido {field!r} en una medición.") from error


def _parse_date(value: Any) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value))
    except (TypeError, ValueError) as error:
        raise ValueError(f"Fecha inválida en medición: {value!r}.") from error


def _parse_clock(value: Any, label: str) -> int:
    if isinstance(value, datetime):
        parsed = value.time()
        minutes = parsed.hour * 60 + parsed.minute
        if parsed.second or parsed.microsecond:
            raise ValueError(f"{label} debe estar alineado a minutos exactos.")
    else:
        try:
            parsed = datetime.strptime(str(value), "%H:%M").time()
        except (TypeError, ValueError) as error:
            raise ValueError(f"{label} debe tener formato HH:MM.") from error
        minutes = parsed.hour * 60 + parsed.minute
    if label == "inicio_intervalo" and minutes % 15 != 0:
        raise ValueError("El inicio del intervalo debe alinearse a marcas de 15 minutos.")
    return minutes


def _validate_band_duration(duration: int) -> int:
    if isinstance(duration, bool) or not isinstance(duration, Integral):
        raise ValueError("La duración de franja debe ser un entero de minutos.")
    duration = int(duration)
    if duration <= 0 or duration % 15 != 0 or 1440 % duration != 0:
        raise ValueError(
            "La duración de franja debe ser positiva, múltiplo de 15 "
            "y dividir las 24 horas."
        )
    return duration


def _normalise_observations(
    observations: Iterable[Any],
    band_duration_minutes: int,
) -> list[dict[str, Any]]:
    duration = _validate_band_duration(band_duration_minutes)
    normalized: list[dict[str, Any]] = []
    unique_keys: set[tuple[Any, ...]] = set()

    for row in observations:
        segment_id = _get_value(row, "segment_id")
        direction = _get_value(row, "direction")
        measurement_date = _parse_date(_get_value(row, "measurement_date"))
        interval_minutes = _parse_clock(_get_value(row, "interval_start"), "inicio_intervalo")
        band_minutes = _parse_clock(_get_value(row, "time_band_start"), "franja")
        state = validate_state(_get_value(row, "state"))

        expected_band = floor(interval_minutes / duration) * duration
        if band_minutes != expected_band:
            raise ValueError(
                "La franja horaria no corresponde al inicio del intervalo "
                "según la duración configurada."
            )

        unique_key = (
            segment_id,
            direction,
            measurement_date,
            interval_minutes,
        )
        if unique_key in unique_keys:
            raise ValueError(
                "Hay mediciones duplicadas para el mismo tramo, sentido, "
                "jornada e intervalo."
            )
        unique_keys.add(unique_key)
        normalized.append(
            {
                "segment_id": segment_id,
                "direction": direction,
                "measurement_date": measurement_date,
                "interval_minutes": interval_minutes,
                "time_band_start": band_minutes,
                "state": state,
            }
        )
    return normalized


def _aggregation_key(row: Mapping[str, Any], group_by: Sequence[str]) -> tuple[Any, ...]:
    values = []
    for field in group_by:
        if field == "measurement_date":
            values.append(row[field].isoformat())
        elif field == "time_band_start":
            values.append(f"{row[field] // 60:02d}:{row[field] % 60:02d}")
        else:
            values.append(row[field])
    return tuple(values)


def count_transitions(
    observations: Iterable[Any],
    *,
    group_by: Sequence[str] = ("segment_id", "direction", "time_band_start"),
    band_duration_minutes: int = 60,
) -> dict[tuple[Any, ...], np.ndarray]:
    """
    Cuenta transiciones consecutivas agrupadas por el alcance solicitado.

    La secuencia se corta internamente por tramo, sentido, fecha y franja.
    Por ello, agrupar por franja suma jornadas independientes sin enlazarlas.
    """
    if not group_by:
        raise ValueError("Indique al menos un campo para agrupar los conteos.")
    invalid_fields = set(group_by) - set(ALLOWED_AGGREGATION_FIELDS)
    if invalid_fields:
        raise ValueError(f"Campos de agrupación no permitidos: {sorted(invalid_fields)}.")
    missing_scope_fields = set(MANDATORY_SCOPE_FIELDS) - set(group_by)
    if missing_scope_fields:
        raise ValueError(
            "La estimación debe conservar separados tramo, sentido y franja; "
            f"faltan: {sorted(missing_scope_fields)}."
        )

    rows = _normalise_observations(observations, band_duration_minutes)
    counts: dict[tuple[Any, ...], np.ndarray] = {}
    sequences: dict[tuple[Any, ...], list[dict[str, Any]]] = defaultdict(list)

    for row in rows:
        # Crear también grupos de observaciones aisladas, que no producen
        # transiciones, para que la estimación informe sus filas pendientes.
        output_key = _aggregation_key(row, group_by)
        counts.setdefault(output_key, np.zeros((3, 3), dtype=int))
        # La fecha y la franja siempre separan secuencias, aunque se agreguen
        # varias jornadas o franjas en la matriz de salida.
        sequence_key = (
            row["segment_id"],
            row["direction"],
            row["measurement_date"],
            row["time_band_start"],
        )
        sequences[sequence_key].append(row)

    for sequence in sequences.values():
        sequence.sort(key=lambda item: item["interval_minutes"])
        for current, following in zip(sequence, sequence[1:]):
            if following["interval_minutes"] - current["interval_minutes"] != 15:
                continue
            output_key = _aggregation_key(current, group_by)
            if output_key not in counts:
                counts[output_key] = np.zeros((3, 3), dtype=int)
            origin = STATE_INDEX[current["state"]]
            destination = STATE_INDEX[following["state"]]
            counts[output_key][origin, destination] += 1

    return counts


def estimate_transition_matrices(
    observations: Iterable[Any],
    *,
    group_by: Sequence[str] = ("segment_id", "direction", "time_band_start"),
    empty_row: str = "pending",
    band_duration_minutes: int = 60,
) -> dict[tuple[Any, ...], TransitionEstimate]:
    """
    Estima filas históricas y opcionalmente usa la fila base como respaldo.

    `empty_row` admite `base` o `pending`. Las probabilidades parciales dejan
    NaN en filas pendientes; `matrix` solo está disponible si todas las filas
    quedaron completas.
    """
    if empty_row not in {"base", "pending"}:
        raise ValueError("empty_row debe ser 'base' o 'pending'.")

    grouped_counts = count_transitions(
        observations,
        group_by=group_by,
        band_duration_minutes=band_duration_minutes,
    )
    base = np.asarray(get_base_matrix(), dtype=float)
    estimates: dict[tuple[Any, ...], TransitionEstimate] = {}

    for key, counts in grouped_counts.items():
        probabilities = np.full((3, 3), np.nan, dtype=float)
        origins: list[str] = []
        pending_rows: list[str] = []
        complete_matrix = np.zeros((3, 3), dtype=float)

        for row_index, state in enumerate(STATES):
            outgoing = int(counts[row_index].sum())
            if outgoing:
                probabilities[row_index] = counts[row_index] / outgoing
                complete_matrix[row_index] = probabilities[row_index]
                origins.append("historica")
            elif empty_row == "base":
                probabilities[row_index] = base[row_index]
                complete_matrix[row_index] = base[row_index]
                origins.append("base_respaldo")
            else:
                origins.append("pendiente")
                pending_rows.append(state)

        matrix = None if pending_rows else complete_matrix
        estimates[key] = TransitionEstimate(
            counts=counts.copy(),
            probabilities=probabilities,
            matrix=matrix,
            row_origins=tuple(origins),  # type: ignore[arg-type]
            pending_rows=tuple(pending_rows),
        )
    return estimates
