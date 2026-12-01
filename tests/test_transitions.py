import numpy as np
import pytest

from core.markov import get_base_matrix
from core.transitions import count_transitions, estimate_transition_matrices


def observation(
    segment,
    direction,
    day,
    interval,
    state,
    band="08:00",
):
    return {
        "segment_id": segment,
        "direction": direction,
        "measurement_date": day,
        "interval_start": interval,
        "time_band_start": band,
        "state": state,
    }


def test_counts_consecutive_transitions_including_stays():
    rows = [
        observation("A", "Norte", "2026-03-01", "08:30", "M"),
        observation("A", "Norte", "2026-03-01", "08:00", "L"),
        observation("A", "Norte", "2026-03-01", "08:15", "L"),
        observation("A", "Norte", "2026-03-01", "08:45", "M"),
    ]
    counts = count_transitions(rows)[("A", "Norte", "08:00")]
    expected = np.zeros((3, 3), dtype=int)
    expected[0, 0] = 1  # L → L, permanencia
    expected[0, 1] = 1  # L → M
    expected[1, 1] = 1  # M → M, permanencia
    np.testing.assert_array_equal(counts, expected)


def test_omits_missing_intervals_and_does_not_join_days_or_bands():
    rows = [
        observation("A", "Norte", "2026-03-01", "08:00", "L"),
        observation("A", "Norte", "2026-03-01", "08:30", "C"),
        observation("A", "Norte", "2026-03-02", "08:00", "C"),
        observation("A", "Norte", "2026-03-02", "08:15", "M"),
        observation("A", "Norte", "2026-03-02", "09:00", "L", "09:00"),
        observation("A", "Norte", "2026-03-02", "09:15", "L", "09:00"),
    ]
    counts = count_transitions(rows)
    morning = counts[("A", "Norte", "08:00")]
    nine_am = counts[("A", "Norte", "09:00")]

    assert morning.sum() == 1
    assert morning[2, 1] == 1
    assert nine_am.sum() == 1
    assert nine_am[0, 0] == 1


def test_aggregates_days_without_cross_day_transition():
    rows = [
        observation("A", "Norte", "2026-03-01", "08:00", "L"),
        observation("A", "Norte", "2026-03-01", "08:15", "M"),
        observation("A", "Norte", "2026-03-02", "08:00", "C"),
        observation("A", "Norte", "2026-03-02", "08:15", "C"),
    ]
    counts = count_transitions(rows)[("A", "Norte", "08:00")]
    assert counts.sum() == 2
    assert counts[0, 1] == 1
    assert counts[2, 2] == 1
    assert counts[1, 2] == 0


def test_never_connects_different_segments_or_directions():
    rows = [
        observation("A", "Norte", "2026-03-01", "08:00", "L"),
        observation("B", "Norte", "2026-03-01", "08:15", "M"),
        observation("A", "Sur", "2026-03-01", "08:15", "C"),
    ]
    counts = count_transitions(rows)
    assert counts[("A", "Norte", "08:00")].sum() == 0
    assert counts[("B", "Norte", "08:00")].sum() == 0
    assert counts[("A", "Sur", "08:00")].sum() == 0


def test_historical_estimates_and_row_provenance_modes():
    rows = [
        observation("A", "Norte", "2026-03-01", "08:00", "L"),
        observation("A", "Norte", "2026-03-01", "08:15", "M"),
        observation("A", "Norte", "2026-03-01", "08:30", "C"),
    ]
    key = ("A", "Norte", "08:00")

    fallback = estimate_transition_matrices(rows, empty_row="base")[key]
    assert fallback.row_origins == ("historica", "historica", "base_respaldo")
    np.testing.assert_allclose(fallback.matrix[0], [0, 1, 0])
    np.testing.assert_allclose(fallback.matrix[1], [0, 0, 1])
    np.testing.assert_allclose(fallback.matrix[2], get_base_matrix()[2])
    assert fallback.counts.sum() == 2

    pending = estimate_transition_matrices(rows, empty_row="pending")[key]
    assert pending.matrix is None
    assert pending.pending_rows == ("C",)
    assert pending.row_origins == ("historica", "historica", "pendiente")
    assert np.isnan(pending.probabilities[2]).all()


def test_single_observation_still_produces_a_pending_estimate_group():
    row = observation("A", "Norte", "2026-03-01", "08:00", "L")
    estimate = estimate_transition_matrices([row], empty_row="pending")

    assert ("A", "Norte", "08:00") in estimate
    assert estimate[("A", "Norte", "08:00")].counts.sum() == 0
    assert estimate[("A", "Norte", "08:00")].pending_rows == ("L", "M", "C")


def test_rejects_duplicate_invalid_or_misaligned_observations():
    duplicate = observation("A", "Norte", "2026-03-01", "08:00", "L")
    with pytest.raises(ValueError, match="duplicadas"):
        count_transitions([duplicate, duplicate])

    with pytest.raises(ValueError, match="15 minutos"):
        count_transitions(
            [observation("A", "Norte", "2026-03-01", "08:07", "L")]
        )
    with pytest.raises(ValueError, match="franja"):
        count_transitions(
            [observation("A", "Norte", "2026-03-01", "08:15", "L", "08:15")]
        )
    with pytest.raises(ValueError, match="conservar separados"):
        count_transitions(
            [observation("A", "Norte", "2026-03-01", "08:00", "L")],
            group_by=("measurement_date",),
        )


def test_can_aggregate_by_date_without_joining_dates():
    rows = [
        observation("A", "Norte", "2026-03-01", "08:00", "L"),
        observation("A", "Norte", "2026-03-01", "08:15", "L"),
        observation("A", "Norte", "2026-03-02", "08:00", "M"),
        observation("A", "Norte", "2026-03-02", "08:15", "M"),
    ]
    counts = count_transitions(
        rows,
        group_by=("segment_id", "direction", "measurement_date", "time_band_start"),
    )
    assert counts[("A", "Norte", "2026-03-01", "08:00")][0, 0] == 1
    assert counts[("A", "Norte", "2026-03-02", "08:00")][1, 1] == 1
