import pytest

from core.markov import BASE_MATRIX_VALUES, classify_state, get_base_matrix


def test_base_matrix_matches_specification_and_is_unchanged():
    expected = (
        (0.72, 0.23, 0.05),
        (0.20, 0.58, 0.22),
        (0.08, 0.32, 0.60),
    )
    assert BASE_MATRIX_VALUES == expected
    assert get_base_matrix() == expected
    assert [sum(row) for row in get_base_matrix()] == pytest.approx([1, 1, 1])


@pytest.mark.parametrize(
    ("travel_time", "expected_state"),
    [
        (0.01, "L"),
        (5, "L"),
        (5.0001, "M"),
        (10, "M"),
        (10.0001, "C"),
    ],
)
def test_classifies_travel_time_boundaries(travel_time, expected_state):
    assert classify_state(travel_time) == expected_state


@pytest.mark.parametrize("travel_time", [0, -1, float("inf"), float("nan"), "abc"])
def test_rejects_invalid_travel_times(travel_time):
    with pytest.raises(ValueError):
        classify_state(travel_time)
