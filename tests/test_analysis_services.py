import numpy as np
import pytest

from core.markov import get_base_matrix
from database.initialize import initialize_database
from services.analysis import (
    compare_segment_forecasts,
    estimate_historical_matrices,
    forecast_distribution,
    forecast_saved_scenario,
)
from services.exceptions import ValidationError
from services.scenarios import create_scenario


def test_estimates_historical_matrices_from_synthetic_demo(tmp_path):
    path = tmp_path / "analysis.db"
    initialize_database(path)

    estimates = estimate_historical_matrices(
        segment_id="TR-001",
        direction="Norte",
        time_band_start="08:00",
        database_path=path,
    )
    estimate = estimates[("TR-001", "Norte", "08:00")]
    assert estimate.counts.sum() == 9
    assert estimate.row_origins == ("historica", "historica", "pendiente")
    assert estimate.matrix is None

    with_fallback = estimate_historical_matrices(
        segment_id="TR-001",
        direction="Norte",
        time_band_start="08:00",
        use_base_fallback=True,
        database_path=path,
    )[("TR-001", "Norte", "08:00")]
    assert with_fallback.matrix is not None
    assert with_fallback.row_origins[2] == "base_respaldo"


def test_forecast_and_segment_comparison_use_common_horizon_and_distribution(tmp_path):
    path = tmp_path / "comparison.db"
    initialize_database(path)

    result = forecast_distribution(
        [0, 0, 1],
        get_base_matrix(),
        4,
        alert_threshold=0.3,
        database_path=path,
    )
    assert result["probabilities"].shape == (5, 3)
    assert result["alerts"].tolist() == [True, True, True, True, True]

    comparisons = compare_segment_forecasts(
        ["TR-001", "TR-002"],
        directions={"TR-001": "Norte", "TR-002": "Este"},
        time_band_start="08:00",
        initial_distribution=[0, 0, 1],
        horizon=4,
        use_base_fallback=True,
        database_path=path,
    )
    assert len(comparisons) == 2
    assert all(item["status"] == "calculado" for item in comparisons)
    assert all(item["probability_congested"] is not None for item in comparisons)
    assert comparisons[0]["difference_from_first"] == pytest.approx(0)
    assert comparisons[1]["difference_from_first"] is not None


def test_saved_scenario_forecast_uses_persisted_alert_threshold(tmp_path):
    path = tmp_path / "scenario-forecast.db"
    initialize_database(path, seed_demo=False)
    scenario = create_scenario(
        name="Alerta",
        matrix=get_base_matrix(),
        initial_vector="C",
        initialization_mode="estado_unico",
        horizon=1,
        alert_threshold=0.5,
        database_path=path,
    )
    forecast = forecast_saved_scenario(scenario.scenario_id, database_path=path)
    np.testing.assert_allclose(forecast["probability_congested"], [1, 0.6])
    assert forecast["alerts"].tolist() == [True, True]


def test_compare_requires_at_least_two_segments_and_directions(tmp_path):
    path = tmp_path / "bad-comparison.db"
    initialize_database(path)
    with pytest.raises(ValidationError):
        compare_segment_forecasts(
            ["TR-001"],
            direction="Norte",
            time_band_start="08:00",
            initial_distribution=[1, 0, 0],
            horizon=1,
            database_path=path,
        )
    with pytest.raises(ValidationError):
        compare_segment_forecasts(
            ["TR-001", "TR-002"],
            time_band_start="08:00",
            initial_distribution=[1, 0, 0],
            horizon=1,
            database_path=path,
        )
