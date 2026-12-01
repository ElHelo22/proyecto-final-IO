"""Persistencia, validación y recuperación de escenarios de Markov."""

from __future__ import annotations

from dataclasses import dataclass
import json
from numbers import Integral
from pathlib import Path
from typing import Any, Sequence

import numpy as np

from core.validation import (
    normalize_count_vector,
    validate_horizon,
    validate_initial_vector,
    validate_state,
    validate_transition_matrix,
)
from database import repositories
from database.connection import connection_scope
from services.exceptions import NotFoundError, ValidationError
from services.settings import get_settings_from_connection, validate_alert_threshold

INITIALIZATION_MODES = {"estado_unico", "distribucion", "conteo_tramos"}


@dataclass(frozen=True)
class ScenarioRecord:
    scenario_id: int
    name: str
    description: str
    matrix: tuple[tuple[float, float, float], ...]
    initial_vector: tuple[float | int, float | int, float | int]
    initialization_mode: str
    horizon: int
    alert_threshold: float
    analyzed_segment_ids: tuple[str, ...]
    created_at: str
    updated_at: str


def _required_name(value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValidationError("El nombre del escenario es obligatorio.")
    return value.strip()


def _description(value: Any) -> str:
    if not isinstance(value, str):
        raise ValidationError("La descripción del escenario debe ser texto.")
    return value.strip()


def _positive_id(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, Integral) or value <= 0:
        raise ValidationError("El identificador del escenario debe ser un entero positivo.")
    return int(value)


def _normalise_vector(
    initial_vector: Any,
    mode: str,
) -> list[float] | list[int]:
    if mode == "estado_unico":
        if isinstance(initial_vector, str):
            state = validate_state(initial_vector)
            return [1.0 if candidate == state else 0.0 for candidate in ("L", "M", "C")]
        vector = validate_initial_vector(initial_vector)
        if not np.count_nonzero(vector) == 1 or not np.isclose(vector.max(), 1.0):
            raise ValidationError(
                "El modo estado_unico requiere un estado (L, M o C) o un vector one-hot."
            )
        return vector.tolist()
    if mode == "distribucion":
        return validate_initial_vector(initial_vector).tolist()
    if mode == "conteo_tramos":
        try:
            raw_values = np.asarray(initial_vector, dtype=object)
            normalize_count_vector(raw_values)
        except (TypeError, ValueError) as error:
            raise ValidationError(str(error)) from error
        return [int(value) for value in raw_values]
    raise ValidationError(
        "Modo de inicialización inválido. Use estado_unico, distribucion o conteo_tramos."
    )


def _normalise_segment_ids(segment_ids: Sequence[str] | None) -> list[str]:
    if segment_ids is None:
        return []
    if isinstance(segment_ids, str):
        raise ValidationError("Los tramos analizados deben ser una lista de identificadores.")
    normalized: list[str] = []
    for segment_id in segment_ids:
        if not isinstance(segment_id, str) or not segment_id.strip():
            raise ValidationError("Cada identificador de tramo debe ser texto no vacío.")
        normalized.append(segment_id.strip())
    if len(set(normalized)) != len(normalized):
        raise ValidationError("No se permiten tramos repetidos en un escenario.")
    return normalized


def _scenario_values(
    *,
    name: Any,
    description: Any,
    matrix: Any,
    initial_vector: Any,
    initialization_mode: Any,
    horizon: Any,
    alert_threshold: Any,
    analyzed_segment_ids: Sequence[str] | None,
) -> dict[str, Any]:
    normalized_name = _required_name(name)
    normalized_description = _description(description)
    if (
        not isinstance(initialization_mode, str)
        or initialization_mode not in INITIALIZATION_MODES
    ):
        raise ValidationError(
            "Modo de inicialización inválido. Use estado_unico, distribucion o conteo_tramos."
        )
    try:
        normalized_matrix = validate_transition_matrix(matrix)
        normalized_vector = _normalise_vector(initial_vector, initialization_mode)
        normalized_horizon = validate_horizon(horizon)
    except ValueError as error:
        if isinstance(error, ValidationError):
            raise
        raise ValidationError(str(error)) from error
    normalized_threshold = validate_alert_threshold(alert_threshold)
    normalized_segments = _normalise_segment_ids(analyzed_segment_ids)

    return {
        "name": normalized_name,
        "description": normalized_description,
        "matrix_json": json.dumps(normalized_matrix.tolist(), allow_nan=False),
        "initial_vector_json": json.dumps(normalized_vector, allow_nan=False),
        "initialization_mode": initialization_mode,
        "horizon": normalized_horizon,
        "alert_threshold": normalized_threshold,
        "analyzed_segment_ids_json": json.dumps(normalized_segments, allow_nan=False),
        "matrix": tuple(tuple(float(value) for value in row) for row in normalized_matrix),
        "initial_vector": tuple(normalized_vector),
        "analyzed_segment_ids": tuple(normalized_segments),
    }


def _check_segments_exist(connection: Any, segment_ids: Sequence[str]) -> None:
    for segment_id in segment_ids:
        if repositories.get_segment(connection, segment_id) is None:
            raise ValidationError(f"El tramo analizado {segment_id!r} no existe.")


def _record_from_row(row: Any) -> ScenarioRecord:
    try:
        matrix = json.loads(row["matrix_json"])
        initial_vector = json.loads(row["initial_vector_json"])
        analyzed_segment_ids = json.loads(row["analyzed_segment_ids_json"])
        values = _scenario_values(
            name=row["name"],
            description=row["description"],
            matrix=matrix,
            initial_vector=initial_vector,
            initialization_mode=row["initialization_mode"],
            horizon=row["horizon"],
            alert_threshold=row["alert_threshold"],
            analyzed_segment_ids=analyzed_segment_ids,
        )
    except (json.JSONDecodeError, TypeError, KeyError) as error:
        raise ValidationError(
            f"El escenario {row['scenario_id']} contiene datos persistidos inválidos."
        ) from error
    return ScenarioRecord(
        scenario_id=int(row["scenario_id"]),
        name=values["name"],
        description=values["description"],
        matrix=values["matrix"],
        initial_vector=values["initial_vector"],
        initialization_mode=values["initialization_mode"],
        horizon=values["horizon"],
        alert_threshold=values["alert_threshold"],
        analyzed_segment_ids=values["analyzed_segment_ids"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def create_scenario(
    *,
    name: str,
    matrix: Any,
    initial_vector: Any,
    initialization_mode: str,
    horizon: int,
    description: str = "",
    alert_threshold: float | None = None,
    analyzed_segment_ids: Sequence[str] | None = None,
    database_path: str | Path | None = None,
) -> ScenarioRecord:
    with connection_scope(database_path) as connection:
        scenario_threshold = (
            get_settings_from_connection(connection).alert_threshold
            if alert_threshold is None
            else alert_threshold
        )
        values = _scenario_values(
            name=name,
            description=description,
            matrix=matrix,
            initial_vector=initial_vector,
            initialization_mode=initialization_mode,
            horizon=horizon,
            alert_threshold=scenario_threshold,
            analyzed_segment_ids=analyzed_segment_ids,
        )
        _check_segments_exist(connection, values["analyzed_segment_ids"])
        database_values = {
            key: values[key]
            for key in (
                "name",
                "description",
                "matrix_json",
                "initial_vector_json",
                "initialization_mode",
                "horizon",
                "alert_threshold",
                "analyzed_segment_ids_json",
            )
        }
        scenario_id = repositories.create_scenario(connection, database_values)
        row = repositories.get_scenario(connection, scenario_id)
        return _record_from_row(row)


def get_scenario(
    scenario_id: int,
    *,
    database_path: str | Path | None = None,
) -> ScenarioRecord:
    validated_id = _positive_id(scenario_id)
    with connection_scope(database_path) as connection:
        row = repositories.get_scenario(connection, validated_id)
        if row is None:
            raise NotFoundError(f"No se encontró el escenario {validated_id}.")
        return _record_from_row(row)


def list_scenarios(
    *,
    database_path: str | Path | None = None,
) -> list[ScenarioRecord]:
    with connection_scope(database_path) as connection:
        return [
            _record_from_row(row)
            for row in repositories.list_scenarios(connection)
        ]


def update_scenario(
    scenario_id: int,
    *,
    name: str | None = None,
    description: str | None = None,
    matrix: Any = None,
    initial_vector: Any = None,
    initialization_mode: str | None = None,
    horizon: int | None = None,
    alert_threshold: float | None = None,
    analyzed_segment_ids: Sequence[str] | None = None,
    database_path: str | Path | None = None,
) -> ScenarioRecord:
    validated_id = _positive_id(scenario_id)
    with connection_scope(database_path) as connection:
        current_row = repositories.get_scenario(connection, validated_id)
        if current_row is None:
            raise NotFoundError(f"No se encontró el escenario {validated_id}.")
        current = _record_from_row(current_row)
        values = _scenario_values(
            name=current.name if name is None else name,
            description=current.description if description is None else description,
            matrix=current.matrix if matrix is None else matrix,
            initial_vector=current.initial_vector if initial_vector is None else initial_vector,
            initialization_mode=(
                current.initialization_mode
                if initialization_mode is None
                else initialization_mode
            ),
            horizon=current.horizon if horizon is None else horizon,
            alert_threshold=(
                current.alert_threshold if alert_threshold is None else alert_threshold
            ),
            analyzed_segment_ids=(
                current.analyzed_segment_ids
                if analyzed_segment_ids is None
                else analyzed_segment_ids
            ),
        )
        _check_segments_exist(connection, values["analyzed_segment_ids"])
        database_values = {
            key: values[key]
            for key in (
                "name",
                "description",
                "matrix_json",
                "initial_vector_json",
                "initialization_mode",
                "horizon",
                "alert_threshold",
                "analyzed_segment_ids_json",
            )
        }
        repositories.update_scenario(connection, validated_id, database_values)
        return _record_from_row(repositories.get_scenario(connection, validated_id))


def delete_scenario(
    scenario_id: int,
    *,
    database_path: str | Path | None = None,
) -> None:
    validated_id = _positive_id(scenario_id)
    with connection_scope(database_path) as connection:
        if repositories.delete_scenario(connection, validated_id) == 0:
            raise NotFoundError(f"No se encontró el escenario {validated_id}.")
