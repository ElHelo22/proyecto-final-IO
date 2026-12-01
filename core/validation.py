"""Validaciones compartidas y tolerancias numéricas del modelo."""

from __future__ import annotations

from numbers import Integral
from typing import Sequence

import numpy as np

STATES = ("L", "M", "C")
PROBABILITY_TOLERANCE = 1e-9
STATIONARY_TOLERANCE = 1e-9
CONVERGENCE_TOLERANCE = 1e-6


def _as_finite_array(values: object, name: str) -> np.ndarray:
    try:
        array = np.asarray(values, dtype=float)
    except (TypeError, ValueError) as error:
        raise ValueError(f"{name} debe contener valores numéricos.") from error
    if not np.all(np.isfinite(array)):
        raise ValueError(f"{name} debe contener únicamente valores finitos.")
    return array


def validate_state(state: str) -> str:
    """Valida y devuelve un estado de la cadena."""
    if state not in STATES:
        raise ValueError(f"Estado inválido: {state!r}. Use L, M o C.")
    return state


def validate_transition_matrix(matrix: object) -> np.ndarray:
    """Valida una matriz de transición 3×3 y devuelve una copia numérica."""
    values = _as_finite_array(matrix, "La matriz")
    if values.shape != (3, 3):
        raise ValueError("La matriz de transición debe tener dimensión 3×3.")
    if np.any(values < 0) or np.any(values > 1):
        raise ValueError("Las probabilidades de la matriz deben estar entre 0 y 1.")
    if not np.allclose(
        values.sum(axis=1),
        1.0,
        atol=PROBABILITY_TOLERANCE,
        rtol=0.0,
    ):
        raise ValueError(
            f"La suma de cada fila debe ser 1 (tolerancia {PROBABILITY_TOLERANCE:g})."
        )
    return values.copy()


def validate_initial_vector(vector: object) -> np.ndarray:
    """Valida una distribución inicial en el orden L, M, C."""
    values = _as_finite_array(vector, "El vector inicial")
    if values.shape != (3,):
        raise ValueError("El vector inicial debe tener dimensión 3 (L, M, C).")
    if np.any(values < 0):
        raise ValueError("El vector inicial no puede contener valores negativos.")
    if not np.isclose(
        values.sum(),
        1.0,
        atol=PROBABILITY_TOLERANCE,
        rtol=0.0,
    ):
        raise ValueError(
            f"La suma del vector inicial debe ser 1 "
            f"(tolerancia {PROBABILITY_TOLERANCE:g})."
        )
    return values.copy()


def normalize_count_vector(counts: object) -> tuple[np.ndarray, int]:
    """Valida conteos enteros no negativos y los normaliza por el total."""
    raw_values = np.asarray(counts, dtype=object)
    if raw_values.shape != (3,):
        raise ValueError("Los conteos iniciales deben tener dimensión 3 (L, M, C).")

    validated: list[int] = []
    for value in raw_values:
        if isinstance(value, (bool, np.bool_)) or not isinstance(value, Integral):
            raise ValueError("Los conteos iniciales deben ser números enteros.")
        if value < 0:
            raise ValueError("Los conteos iniciales no pueden ser negativos.")
        validated.append(int(value))

    total = sum(validated)
    if total <= 0:
        raise ValueError("El total de conteos iniciales debe ser positivo.")
    return np.asarray(validated, dtype=float) / total, total


def validate_horizon(horizon: object) -> int:
    """Valida que el horizonte sea un entero no negativo."""
    if isinstance(horizon, (bool, np.bool_)) or not isinstance(horizon, Integral):
        raise ValueError("El horizonte debe ser un entero no negativo.")
    if horizon < 0:
        raise ValueError("El horizonte debe ser un entero no negativo.")
    return int(horizon)
