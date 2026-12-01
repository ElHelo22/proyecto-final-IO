"""Proyecciones discretas y conteos esperados para cadenas de Markov."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from core.validation import (
    normalize_count_vector,
    validate_horizon,
    validate_initial_vector,
    validate_transition_matrix,
)


@dataclass(frozen=True)
class CountProjection:
    """Mantiene separadas la probabilidad y la cantidad esperada de tramos."""

    probabilities: np.ndarray
    expected_counts: np.ndarray
    initial_total: int


def project_distribution(
    initial_vector: object,
    transition_matrix: object,
    horizon: int,
) -> np.ndarray:
    """Calcula v(h) = v(0) × P^h y devuelve una distribución L, M, C."""
    initial = validate_initial_vector(initial_vector)
    matrix = validate_transition_matrix(transition_matrix)
    steps = validate_horizon(horizon)
    projected = initial @ np.linalg.matrix_power(matrix, steps)
    return projected


def project_evolution(
    initial_vector: object,
    transition_matrix: object,
    horizon: int,
) -> np.ndarray:
    """Devuelve v(0), …, v(h); h transiciones producen h+1 filas."""
    initial = validate_initial_vector(initial_vector)
    matrix = validate_transition_matrix(transition_matrix)
    steps = validate_horizon(horizon)
    evolution = np.empty((steps + 1, 3), dtype=float)
    evolution[0] = initial
    for step in range(1, steps + 1):
        evolution[step] = evolution[step - 1] @ matrix
    return evolution


def project_counts(
    initial_counts: object,
    transition_matrix: object,
    horizon: int,
) -> CountProjection:
    """Proyecta conteos normalizados y reescala a conteos esperados."""
    initial_distribution, total = normalize_count_vector(initial_counts)
    probabilities = project_evolution(initial_distribution, transition_matrix, horizon)
    return CountProjection(
        probabilities=probabilities,
        expected_counts=probabilities * total,
        initial_total=total,
    )
