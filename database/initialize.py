"""Inicialización idempotente del esquema y los datos sintéticos de demostración."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path
import sqlite3

from database.connection import PROJECT_ROOT, get_connection
from database.schema import DEFAULT_SETTINGS, SCHEMA_SQL

DEMO_CSV_PATH = PROJECT_ROOT / "data" / "demo.csv"


def seed_demo_data(
    connection: sqlite3.Connection,
    csv_path: str | Path = DEMO_CSV_PATH,
) -> int:
    """Inserta los registros del CSV sin duplicar datos ya existentes."""
    inserted_count = 0
    with Path(csv_path).open("r", encoding="utf-8", newline="") as demo_file:
        reader = csv.DictReader(demo_file)
        for row in reader:
            connection.execute(
                """
                INSERT OR IGNORE INTO segments (segment_id, name, description)
                VALUES (?, ?, ?)
                """,
                (row["segment_id"], row["segment_name"], row["segment_description"]),
            )
            cursor = connection.execute(
                """
                INSERT OR IGNORE INTO measurements (
                    segment_id, direction, measurement_date, interval_start,
                    time_band_start, travel_time_minutes, state, data_origin
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    row["segment_id"],
                    row["direction"],
                    row["measurement_date"],
                    row["interval_start"],
                    row["time_band_start"],
                    float(row["travel_time_minutes"]),
                    row["state"],
                    row["data_origin"],
                ),
            )
            inserted_count += cursor.rowcount
    return inserted_count


def initialize_database(
    path: str | Path | None = None,
    *,
    seed_demo: bool = True,
) -> dict[str, int]:
    """Crea las tablas y, opcionalmente, carga datos de demostración de forma idempotente."""
    connection = get_connection(path)
    try:
        connection.executescript(SCHEMA_SQL)
        with connection:
            for key, value in DEFAULT_SETTINGS.items():
                connection.execute(
                    """
                    INSERT OR IGNORE INTO app_settings (setting_key, setting_value)
                    VALUES (?, ?)
                    """,
                    (key, value),
                )
            seeded_count = seed_demo_data(connection, DEMO_CSV_PATH) if seed_demo else 0
            segment_count = connection.execute(
                "SELECT COUNT(*) FROM segments"
            ).fetchone()[0]
            measurement_count = connection.execute(
                "SELECT COUNT(*) FROM measurements"
            ).fetchone()[0]
        return {
            "segments": segment_count,
            "measurements": measurement_count,
            "inserted_demo_measurements": seeded_count,
        }
    finally:
        connection.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Inicializa la base SQLite del proyecto.")
    parser.add_argument(
        "--no-demo",
        action="store_true",
        help="Crea el esquema sin cargar el CSV de demostración.",
    )
    args = parser.parse_args()
    result = initialize_database(seed_demo=not args.no_demo)
    print(
        "Base inicializada: "
        f"{result['segments']} tramos, {result['measurements']} mediciones "
        f"({result['inserted_demo_measurements']} nuevas en esta ejecución)."
    )


if __name__ == "__main__":
    main()
