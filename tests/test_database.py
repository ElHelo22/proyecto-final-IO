import sqlite3

import pytest

from database.connection import get_connection
from database.initialize import initialize_database


def test_initialization_creates_schema_and_seeds_demo_data(tmp_path):
    database_path = tmp_path / "test.db"

    result = initialize_database(database_path)
    repeated_result = initialize_database(database_path)

    assert result == {
        "segments": 2,
        "measurements": 48,
        "inserted_demo_measurements": 48,
    }
    assert repeated_result == {
        "segments": 2,
        "measurements": 48,
        "inserted_demo_measurements": 0,
    }

    connection = get_connection(database_path)
    try:
        table_names = {
            row["name"]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
        assert {"segments", "measurements", "scenarios", "app_settings"} <= table_names

        origins = {
            row["data_origin"]
            for row in connection.execute("SELECT DISTINCT data_origin FROM measurements")
        }
        assert origins == {"sintetico"}
        assert connection.execute(
            "SELECT COUNT(DISTINCT measurement_date) FROM measurements"
        ).fetchone()[0] == 3
        assert connection.execute(
            "SELECT COUNT(DISTINCT time_band_start) FROM measurements"
        ).fetchone()[0] == 2
    finally:
        connection.close()


def test_measurement_constraints_reject_invalid_data_and_duplicates(tmp_path):
    database_path = tmp_path / "constraints.db"
    initialize_database(database_path, seed_demo=False)
    connection = get_connection(database_path)
    try:
        connection.execute(
            "INSERT INTO segments (segment_id, name) VALUES ('TEST', 'Tramo de prueba')"
        )
        valid_measurement = (
            "TEST", "Norte", "2026-03-01", "08:00", "08:00", 5.0, "L", "sintetico"
        )
        connection.execute(
            """
            INSERT INTO measurements (
                segment_id, direction, measurement_date, interval_start,
                time_band_start, travel_time_minutes, state, data_origin
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            valid_measurement,
        )
        connection.commit()

        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                """
                INSERT INTO measurements (
                    segment_id, direction, measurement_date, interval_start,
                    time_band_start, travel_time_minutes, state, data_origin
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                valid_measurement,
            )

        invalid_measurement = (
            "TEST", "Norte", "2026-03-01", "08:07", "08:00", 0, "X", "sintetico"
        )
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                """
                INSERT INTO measurements (
                    segment_id, direction, measurement_date, interval_start,
                    time_band_start, travel_time_minutes, state, data_origin
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                invalid_measurement,
            )
    finally:
        connection.close()


def test_foreign_keys_are_enforced(tmp_path):
    database_path = tmp_path / "foreign-keys.db"
    initialize_database(database_path, seed_demo=False)
    connection = get_connection(database_path)
    try:
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                """
                INSERT INTO measurements (
                    segment_id, direction, measurement_date, interval_start,
                    time_band_start, travel_time_minutes, state
                ) VALUES ('MISSING', 'Norte', '2026-03-01', '08:00', '08:00', 4, 'L')
                """
            )
    finally:
        connection.close()
