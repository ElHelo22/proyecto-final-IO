import numpy as np
import pytest

from core.markov import get_base_matrix
from database.initialize import initialize_database
from services.analysis import forecast_saved_scenario
from services.exceptions import NotFoundError, ValidationError
from services.measurements import create_segment
from services.scenarios import (
    create_scenario,
    delete_scenario,
    get_scenario,
    list_scenarios,
    update_scenario,
)


@pytest.fixture
def database_path(tmp_path):
    path = tmp_path / "scenarios.db"
    initialize_database(path, seed_demo=False)
    create_segment("TR-1", "Tramo 1", database_path=path)
    return path


def test_scenario_round_trip_update_and_delete(database_path):
    base_matrix = get_base_matrix()
    scenario = create_scenario(
        name="Escenario prueba",
        description="Persistencia",
        matrix=base_matrix,
        initial_vector="C",
        initialization_mode="estado_unico",
        horizon=4,
        alert_threshold=0.61,
        analyzed_segment_ids=["TR-1"],
        database_path=database_path,
    )
    assert scenario.initial_vector == (0.0, 0.0, 1.0)
    assert scenario.alert_threshold == 0.61
    assert scenario.analyzed_segment_ids == ("TR-1",)
    initialize_database(database_path, seed_demo=False)
    assert get_scenario(scenario.scenario_id, database_path=database_path) == scenario
    assert len(list_scenarios(database_path=database_path)) == 1

    modified = [list(row) for row in base_matrix]
    modified[2][1] += 0.12
    modified[2][2] -= 0.12
    updated = update_scenario(
        scenario.scenario_id,
        name="Escenario C a M",
        matrix=modified,
        alert_threshold=0.5,
        database_path=database_path,
    )
    assert updated.name == "Escenario C a M"
    assert updated.matrix[2] == pytest.approx((0.08, 0.44, 0.48))
    assert get_base_matrix() == base_matrix

    delete_scenario(scenario.scenario_id, database_path=database_path)
    with pytest.raises(NotFoundError):
        get_scenario(scenario.scenario_id, database_path=database_path)


def test_count_scenario_persists_counts_and_forecasts_expected_counts(database_path):
    scenario = create_scenario(
        name="Conteo inicial",
        matrix=get_base_matrix(),
        initial_vector=[10, 20, 70],
        initialization_mode="conteo_tramos",
        horizon=2,
        database_path=database_path,
    )
    assert scenario.initial_vector == (10, 20, 70)
    forecast = forecast_saved_scenario(scenario.scenario_id, database_path=database_path)
    assert forecast["expected_counts"].shape == (3, 3)
    np.testing.assert_allclose(forecast["expected_counts"][0], [10, 20, 70])
    assert forecast["expected_counts"][1].sum() == pytest.approx(100)
    assert forecast["alert_threshold"] == 0.5


def test_scenario_rejects_invalid_matrix_vector_threshold_and_unknown_segment(database_path):
    arguments = {
        "name": "Inválido",
        "matrix": get_base_matrix(),
        "initial_vector": [0, 0, 1],
        "initialization_mode": "estado_unico",
        "horizon": 4,
        "database_path": database_path,
    }
    with pytest.raises(ValidationError):
        create_scenario(**{**arguments, "matrix": [[1, 1, 1]] * 3})
    with pytest.raises(ValidationError):
        create_scenario(**{**arguments, "alert_threshold": 0})
    with pytest.raises(ValidationError):
        create_scenario(**{**arguments, "analyzed_segment_ids": ["NO-EXISTE"]})
    with pytest.raises(ValidationError):
        create_scenario(
            **{
                **arguments,
                "initial_vector": [0.2, 0.3, 0.5],
            }
        )
