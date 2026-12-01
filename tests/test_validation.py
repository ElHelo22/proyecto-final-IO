import numpy as np
import pytest

from core.markov import get_base_matrix
from core.validation import (
    CONVERGENCE_TOLERANCE,
    PROBABILITY_TOLERANCE,
    STATIONARY_TOLERANCE,
    normalize_count_vector,
    validate_horizon,
    validate_initial_vector,
    validate_transition_matrix,
)


def test_tolerances_and_base_matrix_are_valid():
    assert PROBABILITY_TOLERANCE == 1e-9
    assert STATIONARY_TOLERANCE == 1e-9
    assert CONVERGENCE_TOLERANCE == 1e-6
    assert validate_transition_matrix(get_base_matrix()).shape == (3, 3)


@pytest.mark.parametrize(
    "matrix",
    [
        [[1, 0], [0, 1]],
        [[1, 0, 0], [0, 0.5, 0.5], [0, 0, 0.9]],
        [[1.01, -0.01, 0], [0, 1, 0], [0, 0, 1]],
        [[float("nan"), 0, 0], [0, 1, 0], [0, 0, 1]],
    ],
)
def test_rejects_invalid_matrices(matrix):
    with pytest.raises(ValueError):
        validate_transition_matrix(matrix)


@pytest.mark.parametrize("vector", [[1, 0], [-0.1, 0.6, 0.5], [0.2, 0.2, 0.2]])
def test_rejects_invalid_distributions(vector):
    with pytest.raises(ValueError):
        validate_initial_vector(vector)


def test_validates_count_vectors_and_horizons():
    distribution, total = normalize_count_vector([2, 3, 5])
    np.testing.assert_allclose(distribution, [0.2, 0.3, 0.5])
    assert total == 10
    assert validate_horizon(0) == 0
    assert validate_horizon(np.int64(4)) == 4
    for counts in ([0, 0, 0], [1, -1, 2], [1, 2.0, 3]):
        with pytest.raises(ValueError):
            normalize_count_vector(counts)
    for horizon in (-1, 1.5, True):
        with pytest.raises(ValueError):
            validate_horizon(horizon)
