"""Conexiones SQLite y ubicación predeterminada de la base de datos."""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATABASE_PATH = PROJECT_ROOT / "data" / "monitor_congestion.db"
DATABASE_PATH_ENV = "MONITOR_CONGESTION_DB"


def get_database_path(path: str | Path | None = None) -> Path:
    """Devuelve la ruta solicitada o la ruta configurada para la aplicación."""
    if path is not None:
        return Path(path).expanduser().resolve()

    configured_path = os.environ.get(DATABASE_PATH_ENV)
    if configured_path:
        return Path(configured_path).expanduser().resolve()

    return DEFAULT_DATABASE_PATH


def get_connection(path: str | Path | None = None) -> sqlite3.Connection:
    """Abre SQLite con claves foráneas activadas y filas accesibles por nombre."""
    database_path = get_database_path(path)
    database_path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(database_path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


@contextmanager
def connection_scope(path: str | Path | None = None) -> Iterator[sqlite3.Connection]:
    """Administra una conexión transaccional y garantiza su cierre."""
    connection = get_connection(path)
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
