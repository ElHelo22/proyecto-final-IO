"""Distribuciones estacionarias y condiciones de comportamiento asintótico."""

from __future__ import annotations

from dataclasses import dataclass
from math import gcd
from typing import Iterable

import numpy as np

from core.validation import (
    CONVERGENCE_TOLERANCE,
    STATES,
    STATIONARY_TOLERANCE,
    validate_horizon,
    validate_transition_matrix,
)


@dataclass(frozen=True)
class StationaryAnalysis:
    """Resultado estacionario y diagnóstico matemático de la cadena."""

    distribution: np.ndarray
    congested_proportion: float
    irreducible: bool
    aperiodic: bool | None
    recurrent_classes: tuple[tuple[str, ...], ...]
    recurrent_class_periods: tuple[int, ...]
    unique_stationary_distribution: bool
    convergence_guaranteed_from_any_initial_state: bool
    numerical_convergence_confirmed: bool | None
    explanation: str


def _reachable(start: int, adjacency: list[list[int]]) -> set[int]:
    visited = {start}
    pending = [start]
    while pending:
        node = pending.pop()
        for neighbor in adjacency[node]:
            if neighbor not in visited:
                visited.add(neighbor)
                pending.append(neighbor)
    return visited


def _communicating_classes(matrix: np.ndarray) -> list[tuple[int, ...]]:
    adjacency = [
        [column for column, probability in enumerate(row) if probability > 0]
        for row in matrix
    ]
    reachability = [_reachable(state, adjacency) for state in range(3)]
    remaining = set(range(3))
    classes: list[tuple[int, ...]] = []

    while remaining:
        state = min(remaining)
        component = tuple(
            candidate
            for candidate in sorted(remaining)
            if candidate in reachability[state] and state in reachability[candidate]
        )
        classes.append(component)
        remaining.difference_update(component)
    return classes


def _is_closed_class(component: tuple[int, ...], matrix: np.ndarray) -> bool:
    outside = set(range(3)) - set(component)
    return all(
        matrix[state, destination] == 0
        for state in component
        for destination in outside
    )


def _class_period(component: tuple[int, ...], matrix: np.ndarray) -> int:
    """Calcula gcd de longitudes de ciclo para una clase fuertemente conexa."""
    allowed = set(component)
    root = component[0]
    distances = {root: 0}
    pending = [root]
    while pending:
        state = pending.pop(0)
        for destination in range(3):
            if (
                destination in allowed
                and matrix[state, destination] > 0
                and destination not in distances
            ):
                distances[destination] = distances[state] + 1
                pending.append(destination)

    period = 0
    for state in component:
        for destination in range(3):
            if destination in allowed and matrix[state, destination] > 0:
                period = gcd(
                    period,
                    abs(distances[state] + 1 - distances[destination]),
                )
    return period or 1


def _stationary_for_closed_class(
    component: tuple[int, ...],
    matrix: np.ndarray,
) -> np.ndarray:
    submatrix = matrix[np.ix_(component, component)]
    size = len(component)
    system = submatrix.T - np.eye(size)
    system[-1, :] = 1.0
    target = np.zeros(size, dtype=float)
    target[-1] = 1.0
    distribution = np.linalg.solve(system, target)

    if np.any(distribution < -STATIONARY_TOLERANCE):
        raise ArithmeticError("No se pudo resolver una distribución estacionaria válida.")
    distribution = np.clip(distribution, 0.0, None)
    distribution /= distribution.sum()
    return distribution


def _find_stationary_distribution(matrix: np.ndarray) -> tuple[np.ndarray, list[tuple[int, ...]]]:
    classes = _communicating_classes(matrix)
    closed_classes = [component for component in classes if _is_closed_class(component, matrix)]
    distribution = np.zeros(3, dtype=float)

    # Si hay varias clases cerradas existen varias distribuciones estacionarias.
    # Se devuelve su promedio uniforme como representante reproducible y válido.
    class_weight = 1.0 / len(closed_classes)
    for component in closed_classes:
        class_distribution = _stationary_for_closed_class(component, matrix)
        for local_index, global_index in enumerate(component):
            distribution[global_index] += class_weight * class_distribution[local_index]

    return distribution, closed_classes


def stationary_distribution(matrix: object) -> np.ndarray:
    """Calcula una distribución π válida que satisface πP = π."""
    transition = validate_transition_matrix(matrix)
    distribution, _ = _find_stationary_distribution(transition)
    if (
        np.any(distribution < 0)
        or not np.isclose(distribution.sum(), 1.0, atol=STATIONARY_TOLERANCE, rtol=0)
        or not np.allclose(
            distribution @ transition,
            distribution,
            atol=STATIONARY_TOLERANCE,
            rtol=0,
        )
    ):
        raise ArithmeticError("La distribución calculada no satisface πP = π.")
    return distribution


def _numerical_convergence_check(
    matrix: np.ndarray,
    stationary: np.ndarray,
    tolerance: float,
    max_iterations: int,
) -> bool:
    current = np.eye(3, dtype=float)
    for _ in range(max_iterations + 1):
        if np.max(np.abs(current - stationary)) <= tolerance:
            return True
        current = current @ matrix
    return False


def analyze_stationarity(
    matrix: object,
    *,
    convergence_tolerance: float = CONVERGENCE_TOLERANCE,
    max_iterations: int = 10000,
) -> StationaryAnalysis:
    """Evalúa estacionariedad, clases recurrentes, periodo y convergencia."""
    transition = validate_transition_matrix(matrix)
    if not np.isfinite(convergence_tolerance) or convergence_tolerance <= 0:
        raise ValueError("La tolerancia de convergencia debe ser positiva y finita.")
    iterations = validate_horizon(max_iterations)

    classes = _communicating_classes(transition)
    closed_classes = [component for component in classes if _is_closed_class(component, transition)]
    irreducible = len(classes) == 1
    periods = tuple(_class_period(component, transition) for component in closed_classes)
    aperiodic = periods[0] == 1 if irreducible else None
    unique = len(closed_classes) == 1
    convergence_guaranteed = unique and periods[0] == 1

    stationary = stationary_distribution(transition)
    numerical = (
        _numerical_convergence_check(
            transition,
            stationary,
            convergence_tolerance,
            iterations,
        )
        if convergence_guaranteed
        else None
    )

    class_labels = tuple(
        tuple(STATES[state] for state in component) for component in closed_classes
    )
    if irreducible and aperiodic:
        explanation = (
            "La cadena es finita, irreducible y aperiódica: existe una distribución "
            "estacionaria única y las proyecciones convergen a ella desde cualquier "
            "estado inicial. La comprobación numérica es complementaria."
        )
    elif irreducible:
        explanation = (
            "La cadena es irreducible, pero periódica: la distribución estacionaria "
            "es única; no se garantiza la convergencia de las distribuciones "
            "proyectadas desde cualquier estado."
        )
    elif unique and convergence_guaranteed:
        explanation = (
            "La cadena es reducible, pero tiene una única clase recurrente cerrada "
            "aperiódica: la distribución estacionaria es única y las proyecciones "
            "convergen a ella desde cualquier estado inicial."
        )
    elif unique:
        explanation = (
            "La cadena tiene una única clase recurrente cerrada, por lo que su "
            "distribución estacionaria es única; esa clase es periódica y no se "
            "garantiza convergencia general de las proyecciones."
        )
    else:
        explanation = (
            "La cadena tiene varias clases recurrentes cerradas. Hay más de una "
            "distribución estacionaria y no se garantiza convergencia general a "
            "una distribución única. El vector mostrado es un representante "
            "válido (promedio uniforme de las distribuciones de esas clases), "
            "no una distribución estacionaria única."
        )

    return StationaryAnalysis(
        distribution=stationary,
        congested_proportion=float(stationary[2]),
        irreducible=irreducible,
        aperiodic=aperiodic,
        recurrent_classes=class_labels,
        recurrent_class_periods=periods,
        unique_stationary_distribution=unique,
        convergence_guaranteed_from_any_initial_state=convergence_guaranteed,
        numerical_convergence_confirmed=numerical,
        explanation=explanation,
    )
