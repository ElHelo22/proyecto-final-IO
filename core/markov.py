"""Estados de congestión y matriz de transición base inmutable."""

from __future__ import annotations

import math

from core.validation import STATES

# Filas: estado de origen; columnas: estado de destino. Orden L, M, C.
BASE_MATRIX_VALUES = (
    (0.72, 0.23, 0.05),
    (0.20, 0.58, 0.22),
    (0.08, 0.32, 0.60),
)


def get_base_matrix() -> tuple[tuple[float, ...], ...]:
    """Devuelve la matriz base como tuplas para evitar mutaciones accidentales."""
    return tuple(tuple(row) for row in BASE_MATRIX_VALUES)


def classify_state(travel_time_minutes: float) -> str:
    """Clasifica el tiempo de recorrido usando los umbrales del Equipo 09."""
    if isinstance(travel_time_minutes, bool):
        raise ValueError("El tiempo de recorrido debe ser un número positivo.")
    try:
        travel_time = float(travel_time_minutes)
    except (TypeError, ValueError) as error:
        raise ValueError("El tiempo de recorrido debe ser un número positivo.") from error
    if not math.isfinite(travel_time) or travel_time <= 0:
        raise ValueError("El tiempo de recorrido debe ser estrictamente positivo.")
    if travel_time <= 5:
        return "L"
    if travel_time <= 10:
        return "M"
    return "C"
