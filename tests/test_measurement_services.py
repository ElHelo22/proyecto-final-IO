import pytest

from database.initialize import initialize_database
from services.exceptions import (
    DuplicateMeasurementError,
    NotFoundError,
    ValidationError,
)
from services.measurements import (
    create_measurement,
    create_segment,
    delete_measurement,
    get_measurement,
    list_measurements,
    list_segments,
    update_measurement,
    update_segment,
)


@pytest.fixture
def database_path(tmp_path):
    path = tmp_path / "measurements.db"
    initialize_database(path, seed_demo=False)
    create_segment("TR-TEST", "Tramo de prueba", database_path=path)
    return path


def make_measurement(database_path, **overrides):
    values = {
        "segment_id": "TR-TEST",
        "direction": "Norte",
        "measurement_date": "2026-04-01",
        "interval_start": "08:00",
        "travel_time_minutes": 5,
        "data_origin": "real_anonimizado",
        "database_path": database_path,
    }
    values.update(overrides)
    return create_measurement(**values)


def test_measurement_create_classifies_and_persists_with_filters(database_path):
    created = make_measurement(database_path, travel_time_minutes=5.01)
    assert created["state"] == "M"
    assert created["time_band_start"] == "08:00"
    assert created["data_origin"] == "real_anonimizado"

    stored = get_measurement(created["measurement_id"], database_path=database_path)
    assert stored == created
    filtered = list_measurements(
        segment_id="TR-TEST",
        direction="Norte",
        date_from="2026-04-01",
        date_to="2026-04-01",
        state="M",
        database_path=database_path,
    )
    assert len(filtered) == 1
    assert filtered[0]["measurement_id"] == created["measurement_id"]


def test_measurement_edit_reclassifies_and_duplicate_update_rolls_back(database_path):
    first = make_measurement(database_path, interval_start="08:00")
    second = make_measurement(database_path, interval_start="08:15")

    updated = update_measurement(
        first["measurement_id"],
        travel_time_minutes=10.01,
        database_path=database_path,
    )
    assert updated["state"] == "C"

    with pytest.raises(DuplicateMeasurementError):
        update_measurement(
            first["measurement_id"],
            interval_start="08:15",
            database_path=database_path,
        )
    assert get_measurement(first["measurement_id"], database_path=database_path)[
        "interval_start"
    ] == "08:00"
    assert get_measurement(second["measurement_id"], database_path=database_path)[
        "interval_start"
    ] == "08:15"


def test_measurement_rejects_invalid_duration_interval_origin_and_missing_segment(database_path):
    for duration in (0, -2, float("inf")):
        with pytest.raises(ValidationError):
            make_measurement(database_path, travel_time_minutes=duration)
    with pytest.raises(ValidationError, match="15 minutos"):
        make_measurement(database_path, interval_start="08:07")
    with pytest.raises(ValidationError, match="origen"):
        make_measurement(database_path, data_origin="desconocido")
    with pytest.raises(ValidationError, match="no existe"):
        make_measurement(database_path, segment_id="NO-EXISTE")


def test_measurement_delete_and_segment_updates(database_path):
    created = make_measurement(database_path)
    delete_measurement(created["measurement_id"], database_path=database_path)
    with pytest.raises(NotFoundError):
        get_measurement(created["measurement_id"], database_path=database_path)
    with pytest.raises(NotFoundError):
        delete_measurement(created["measurement_id"], database_path=database_path)

    updated = update_segment(
        "TR-TEST",
        name="Nombre actualizado",
        description="Descripción",
        database_path=database_path,
    )
    assert updated["name"] == "Nombre actualizado"
    assert updated["description"] == "Descripción"
    assert len(list_segments(database_path=database_path)) == 1


def test_date_validation_and_edit_reject_unknown_fields(database_path):
    with pytest.raises(ValidationError):
        make_measurement(database_path, measurement_date="01/04/2026")
    created = make_measurement(database_path)
    with pytest.raises(ValidationError, match="desconocidos"):
        update_measurement(
            created["measurement_id"],
            state="C",
            database_path=database_path,
        )
