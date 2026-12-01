import pytest

from database.initialize import initialize_database
from services.exceptions import ValidationError
from services.measurements import create_measurement, create_segment, get_measurement
from services.settings import get_settings, update_settings


def test_default_settings_and_update_persist(database_path):
    settings = get_settings(database_path)
    assert settings.interval_minutes == 15
    assert settings.time_band_duration_minutes == 60
    assert settings.alert_threshold == 0.5

    updated = update_settings(
        time_band_duration_minutes=30,
        alert_threshold=0.75,
        database_path=database_path,
    )
    assert updated.time_band_duration_minutes == 30
    assert updated.alert_threshold == 0.75
    initialize_database(database_path, seed_demo=False)
    assert get_settings(database_path) == updated


def test_changing_band_duration_recalculates_existing_measurement_bands(tmp_path):
    path = tmp_path / "bands.db"
    initialize_database(path, seed_demo=False)
    create_segment("TR-1", "Tramo 1", database_path=path)
    measurement = create_measurement(
        "TR-1",
        "Norte",
        "2026-04-01",
        "08:30",
        4,
        data_origin="sintetico",
        database_path=path,
    )
    assert measurement["time_band_start"] == "08:00"

    update_settings(time_band_duration_minutes=30, database_path=path)
    persisted = get_measurement(measurement["measurement_id"], database_path=path)
    assert persisted["time_band_start"] == "08:30"
    assert get_settings(path).interval_minutes == 15


@pytest.fixture
def database_path(tmp_path):
    path = tmp_path / "settings.db"
    initialize_database(path, seed_demo=False)
    return path


@pytest.mark.parametrize("duration", [0, 10, 20, 1441, True])
def test_rejects_invalid_band_durations(database_path, duration):
    with pytest.raises(ValidationError):
        update_settings(time_band_duration_minutes=duration, database_path=database_path)


@pytest.mark.parametrize("threshold", [0, -0.1, 1.01, float("nan"), float("inf")])
def test_rejects_invalid_alert_thresholds(database_path, threshold):
    with pytest.raises(ValidationError):
        update_settings(alert_threshold=threshold, database_path=database_path)
