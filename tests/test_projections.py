import numpy as np
import pytest

from core.markov import get_base_matrix
from core.projections import project_counts, project_distribution, project_evolution


def test_projection_horizons_zero_one_and_four():
    matrix = np.asarray(get_base_matrix())
    initial = [0, 0, 1]

    np.testing.assert_allclose(project_distribution(initial, matrix, 0), initial)
    np.testing.assert_allclose(project_distribution(initial, matrix, 1), [0.08, 0.32, 0.60])

    evolution = project_evolution(initial, matrix, 4)
    assert evolution.shape == (5, 3)  # v0, v1, v2, v3, v4
    np.testing.assert_allclose(evolution[0], initial)
    np.testing.assert_allclose(evolution[-1], [0.28000448, 0.4047552, 0.31524032], atol=1e-10)
    np.testing.assert_allclose(evolution.sum(axis=1), np.ones(5), atol=1e-12)


def test_count_projection_separates_probabilities_from_expected_counts():
    result = project_counts([10, 20, 70], get_base_matrix(), 1)
    assert result.initial_total == 100
    assert result.probabilities.shape == (2, 3)
    np.testing.assert_allclose(result.expected_counts[0], [10, 20, 70])
    np.testing.assert_allclose(result.expected_counts[1], result.probabilities[1] * 100)
    assert result.expected_counts[1].sum() == pytest.approx(100)


def test_rejects_invalid_projection_inputs():
    with pytest.raises(ValueError):
        project_distribution([0.5, 0.5, 0], get_base_matrix(), -1)
    with pytest.raises(ValueError):
        project_distribution([0, 0, 0], get_base_matrix(), 1)
    with pytest.raises(ValueError):
        project_counts([0, 0, 0], get_base_matrix(), 1)
