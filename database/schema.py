"""Esquema inicial de persistencia para mediciones, tramos y escenarios."""

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS segments (
    segment_id TEXT PRIMARY KEY,
    name TEXT NOT NULL CHECK (length(trim(name)) > 0),
    description TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE TABLE IF NOT EXISTS measurements (
    measurement_id INTEGER PRIMARY KEY AUTOINCREMENT,
    segment_id TEXT NOT NULL,
    direction TEXT NOT NULL CHECK (length(trim(direction)) > 0),
    measurement_date TEXT NOT NULL
        CHECK (
            length(measurement_date) = 10
            AND measurement_date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'
        ),
    interval_start TEXT NOT NULL
        CHECK (
            length(interval_start) = 5
            AND substr(interval_start, 1, 2) BETWEEN '00' AND '23'
            AND substr(interval_start, 3, 1) = ':'
            AND substr(interval_start, 4, 2) IN ('00', '15', '30', '45')
        ),
    time_band_start TEXT NOT NULL
        CHECK (
            length(time_band_start) = 5
            AND substr(time_band_start, 1, 2) BETWEEN '00' AND '23'
            AND substr(time_band_start, 3, 1) = ':'
            AND substr(time_band_start, 4, 2) IN ('00', '15', '30', '45')
        ),
    travel_time_minutes REAL NOT NULL CHECK (travel_time_minutes > 0),
    state TEXT NOT NULL CHECK (state IN ('L', 'M', 'C')),
    data_origin TEXT NOT NULL DEFAULT 'sintetico'
        CHECK (data_origin IN ('sintetico', 'real_anonimizado')),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    FOREIGN KEY (segment_id) REFERENCES segments(segment_id),
    UNIQUE (segment_id, direction, measurement_date, interval_start)
);

CREATE INDEX IF NOT EXISTS idx_measurements_history
    ON measurements (segment_id, direction, measurement_date, time_band_start, interval_start);

CREATE TABLE IF NOT EXISTS scenarios (
    scenario_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL CHECK (length(trim(name)) > 0),
    description TEXT NOT NULL DEFAULT '',
    matrix_json TEXT NOT NULL,
    initial_vector_json TEXT NOT NULL,
    initialization_mode TEXT NOT NULL
        CHECK (initialization_mode IN ('estado_unico', 'distribucion', 'conteo_tramos')),
    horizon INTEGER NOT NULL CHECK (horizon >= 0),
    alert_threshold REAL NOT NULL CHECK (alert_threshold > 0 AND alert_threshold <= 1),
    analyzed_segment_ids_json TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE TABLE IF NOT EXISTS app_settings (
    setting_key TEXT PRIMARY KEY,
    setting_value TEXT NOT NULL
);
"""

DEFAULT_SETTINGS = {
    "interval_minutes": "15",
    "time_band_duration_minutes": "60",
    "alert_threshold": "0.5",
}
