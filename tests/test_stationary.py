import numpy as np
import pytest

from core.markov import get_base_matrix
from core.stationary import analyze_stationarity, stationary_distribution


def test_base_stationary_distribution_satisfies_equation_and_convergence_conditions():
    matrix = np.asarray(get_base_matrix())
    distribution = stationary_distribution(matrix)

    assert np.all(distribution >= 0)
    assert distribution.sum() == pytest.approx(1, abs=1e-9)
    np.testing.assert_allclose(distribution @ matrix, distribution, atol=1e-9)

    analysis = analyze_stationarity(matrix)
    assert analysis.irreducible is True
    assert analysis.aperiodic is True
    assert analysis.unique_stationary_distribution is True
    assert analysis.convergence_guaranteed_from_any_initial_state is True
    assert analysis.numerical_convergence_confirmed is True
    assert analysis.congested_proportion == pytest.approx(distribution[2])


def test_irreducible_periodic_chain_has_unique_stationary_but_no_general_convergence():
    three_cycle = np.array(
        [
            [0, 1, 0],
            [0, 0, 1],
            [1, 0, 0],
        ],
        dtype=float,
    )
    analysis = analyze_stationarity(three_cycle)

    assert analysis.irreducible is True
    assert analysis.aperiodic is False
    assert analysis.recurrent_class_periods == (3,)
    assert analysis.unique_stationary_distribution is True
    assert analysis.convergence_guaranteed_from_any_initial_state is False
    assert analysis.numerical_convergence_confirmed is None
    np.testing.assert_allclose(analysis.distribution, [1 / 3, 1 / 3, 1 / 3])


def test_reducible_chain_can_have_multiple_stationary_distributions():
    identity = np.eye(3)
    analysis = analyze_stationarity(identity)

    assert analysis.irreducible is False
    assert analysis.aperiodic is None
    assert analysis.unique_stationary_distribution is False
    assert analysis.convergence_guaranteed_from_any_initial_state is False
    assert analysis.numerical_convergence_confirmed is None
    assert len(analysis.recurrent_classes) == 3
    np.testing.assert_allclose(analysis.distribution, [1 / 3, 1 / 3, 1 / 3])
    np.testing.assert_allclose(analysis.distribution @ identity, analysis.distribution)


def test_reducible_chain_with_one_closed_aperiodic_class_converges_to_unique_stationary():
    matrix = np.array(
        [
            [0.5, 0.5, 0],
            [0, 1, 0],
            [0, 1, 0],
        ],
        dtype=float,
    )
    analysis = analyze_stationarity(matrix)

    assert analysis.irreducible is False
    assert analysis.unique_stationary_distribution is True
    assert analysis.convergence_guaranteed_from_any_initial_state is True
    assert analysis.numerical_convergence_confirmed is True
    np.testing.assert_allclose(analysis.distribution, [0, 1, 0])
