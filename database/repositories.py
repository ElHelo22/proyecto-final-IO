"""Operaciones SQLite de bajo nivel; no contienen reglas de negocio."""

from __future__ import annotations

import sqlite3
from collections.abc import Mapping, Sequence
from typing import Any


def create_segment(
    connection: sqlite3.Connection,
    segment_id: str,
    name: str,
    description: str,
) -> None:
    connection.execute(
        "INSERT INTO segments (segment_id, name, description) VALUES (?, ?, ?)",
        (segment_id, name, description),
    )


def get_segment(connection: sqlite3.Connection, segment_id: str) -> sqlite3.Row | None:
    return connection.execute(
        "SELECT segment_id, name, description, created_at FROM segments WHERE segment_id = ?",
        (segment_id,),
    ).fetchone()


def list_segments(connection: sqlite3.Connection) -> list[sqlite3.Row]:
    return connection.execute(
        "SELECT segment_id, name, description, created_at FROM segments ORDER BY name, segment_id"
    ).fetchall()


def update_segment(
    connection: sqlite3.Connection,
    segment_id: str,
    name: str,
    description: str,
) -> int:
    cursor = connection.execute(
        "UPDATE segments SET name = ?, description = ? WHERE segment_id = ?",
        (name, description, segment_id),
    )
    return cursor.rowcount


def delete_segment(connection: sqlite3.Connection, segment_id: str) -> int:
    cursor = connection.execute("DELETE FROM segments WHERE segment_id = ?", (segment_id,))
    return cursor.rowcount


def create_measurement(
    connection: sqlite3.Connection,
    values: Mapping[str, Any],
) -> int:
    cursor = connection.execute(
        """
        INSERT INTO measurements (
            segment_id, direction, measurement_date, interval_start,
            time_band_start, travel_time_minutes, state, data_origin
        )
        VALUES (
            :segment_id, :direction, :measurement_date, :interval_start,
            :time_band_start, :travel_time_minutes, :state, :data_origin
        )
        """,
        values,
    )
    return int(cursor.lastrowid)


def get_measurement(
    connection: sqlite3.Connection,
    measurement_id: int,
) -> sqlite3.Row | None:
    return connection.execute(
        "SELECT * FROM measurements WHERE measurement_id = ?",
        (measurement_id,),
    ).fetchone()


def list_measurements(
    connection: sqlite3.Connection,
    filters: Mapping[str, Any] | None = None,
) -> list[sqlite3.Row]:
    filters = filters or {}
    exact_columns = {
        "segment_id": "segment_id",
        "direction": "direction",
        "measurement_date": "measurement_date",
        "time_band_start": "time_band_start",
        "state": "state",
        "data_origin": "data_origin",
    }
    conditions: list[str] = []
    parameters: list[Any] = []
    for filter_name, column in exact_columns.items():
        if filters.get(filter_name) is not None:
            conditions.append(f"{column} = ?")
            parameters.append(filters[filter_name])
    for filter_name, operator in (("date_from", ">="), ("date_to", "<=")):
        if filters.get(filter_name) is not None:
            conditions.append(f"measurement_date {operator} ?")
            parameters.append(filters[filter_name])

    query = "SELECT * FROM measurements"
    if conditions:
        query += " WHERE " + " AND ".join(conditions)
    query += (
        " ORDER BY measurement_date, interval_start, segment_id, direction, measurement_id"
    )
    return connection.execute(query, parameters).fetchall()


def update_measurement(
    connection: sqlite3.Connection,
    measurement_id: int,
    values: Mapping[str, Any],
) -> int:
    allowed_columns = {
        "segment_id",
        "direction",
        "measurement_date",
        "interval_start",
        "time_band_start",
        "travel_time_minutes",
        "state",
        "data_origin",
    }
    if not values or set(values) - allowed_columns:
        raise ValueError("Campos de actualización de medición inválidos.")
    assignments = ", ".join(f"{column} = ?" for column in values)
    cursor = connection.execute(
        f"UPDATE measurements SET {assignments} WHERE measurement_id = ?",
        (*values.values(), measurement_id),
    )
    return cursor.rowcount


def delete_measurement(connection: sqlite3.Connection, measurement_id: int) -> int:
    cursor = connection.execute(
        "DELETE FROM measurements WHERE measurement_id = ?",
        (measurement_id,),
    )
    return cursor.rowcount


def get_settings(connection: sqlite3.Connection) -> dict[str, str]:
    return {
        row["setting_key"]: row["setting_value"]
        for row in connection.execute(
            "SELECT setting_key, setting_value FROM app_settings"
        ).fetchall()
    }


def set_settings(connection: sqlite3.Connection, settings: Mapping[str, str]) -> None:
    connection.executemany(
        """
        INSERT INTO app_settings (setting_key, setting_value) VALUES (?, ?)
        ON CONFLICT(setting_key) DO UPDATE SET setting_value = excluded.setting_value
        """,
        settings.items(),
    )


def update_measurement_bands(
    connection: sqlite3.Connection,
    bands: Sequence[tuple[str, int]],
) -> None:
    connection.executemany(
        "UPDATE measurements SET time_band_start = ? WHERE measurement_id = ?",
        bands,
    )


def list_measurement_interval_starts(
    connection: sqlite3.Connection,
) -> list[sqlite3.Row]:
    return connection.execute(
        "SELECT measurement_id, interval_start FROM measurements"
    ).fetchall()


def create_scenario(
    connection: sqlite3.Connection,
    values: Mapping[str, Any],
) -> int:
    cursor = connection.execute(
        """
        INSERT INTO scenarios (
            name, description, matrix_json, initial_vector_json,
            initialization_mode, horizon, alert_threshold, analyzed_segment_ids_json
        )
        VALUES (
            :name, :description, :matrix_json, :initial_vector_json,
            :initialization_mode, :horizon, :alert_threshold, :analyzed_segment_ids_json
        )
        """,
        values,
    )
    return int(cursor.lastrowid)


def get_scenario(connection: sqlite3.Connection, scenario_id: int) -> sqlite3.Row | None:
    return connection.execute(
        "SELECT * FROM scenarios WHERE scenario_id = ?",
        (scenario_id,),
    ).fetchone()


def list_scenarios(connection: sqlite3.Connection) -> list[sqlite3.Row]:
    return connection.execute(
        "SELECT * FROM scenarios ORDER BY updated_at DESC, scenario_id DESC"
    ).fetchall()


def update_scenario(
    connection: sqlite3.Connection,
    scenario_id: int,
    values: Mapping[str, Any],
) -> int:
    cursor = connection.execute(
        """
        UPDATE scenarios
        SET name = :name,
            description = :description,
            matrix_json = :matrix_json,
            initial_vector_json = :initial_vector_json,
            initialization_mode = :initialization_mode,
            horizon = :horizon,
            alert_threshold = :alert_threshold,
            analyzed_segment_ids_json = :analyzed_segment_ids_json,
            updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
        WHERE scenario_id = :scenario_id
        """,
        {**values, "scenario_id": scenario_id},
    )
    return cursor.rowcount


def delete_scenario(connection: sqlite3.Connection, scenario_id: int) -> int:
    cursor = connection.execute("DELETE FROM scenarios WHERE scenario_id = ?", (scenario_id,))
    return cursor.rowcount
