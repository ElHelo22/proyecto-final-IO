"""Casos de uso que conectan las mediciones persistidas con el motor Markov."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping, Sequence

from core.projections import project_counts, project_distribution, project_evolution
from core.stationary import analyze_stationarity
from core.transitions import TransitionEstimate, estimate_transition_matrices
from core.validation import validate_horizon, validate_initial_vector
from services.exceptions import ValidationError
from services.measurements import list_measurements
from services.scenarios import get_scenario
from services.settings import get_settings, validate_alert_threshold


def estimate_historical_matrices(
    *,
    segment_id: str | None = None,
    direction: str | None = None,
    measurement_date: Any = None,
    date_from: Any = None,
    date_to: Any = None,
    time_band_start: str | None = None,
    use_base_fallback: bool = False,
    aggregate_days: bool = True,
    database_path: str | Path | None = None,
) -> dict[tuple[Any, ...], TransitionEstimate]:
    """Estima matrices por tramo, sentido y franja desde mediciones guardadas."""
    measurements = list_measurements(
        segment_id=segment_id,
        direction=direction,
        measurement_date=measurement_date,
        date_from=date_from,
        date_to=date_to,
        time_band_start=time_band_start,
        database_path=database_path,
    )
    settings = get_settings(database_path)
    group_by = ["segment_id", "direction", "time_band_start"]
    if not aggregate_days:
        group_by.append("measurement_date")
    return estimate_transition_matrices(
        measurements,
        group_by=group_by,
        empty_row="base" if use_base_fallback else "pending",
        band_duration_minutes=settings.time_band_duration_minutes,
    )


def forecast_distribution(
    initial_vector: Any,
    matrix: Any,
    horizon: int,
    *,
    alert_threshold: float | None = None,
    database_path: str | Path | None = None,
) -> dict[str, Any]:
    """Proyecta distribuciones y marca los pasos que superan el umbral de alerta."""
    threshold = (
        get_settings(database_path).alert_threshold
        if alert_threshold is None
        else validate_alert_threshold(alert_threshold)
    )
    evolution = project_evolution(initial_vector, matrix, horizon)
    alerts = evolution[:, 2] > threshold
    return {
        "probabilities": evolution,
        "probability_congested": evolution[:, 2].copy(),
        "alerts": alerts,
        "alert_threshold": threshold,
    }


def forecast_saved_scenario(
    scenario_id: int,
    *,
    database_path: str | Path | None = None,
) -> dict[str, Any]:
    """Recupera parámetros guardados y calcula sus proyecciones y alertas."""
    scenario = get_scenario(scenario_id, database_path=database_path)
    if scenario.initialization_mode == "conteo_tramos":
        projection = project_counts(
            scenario.initial_vector,
            scenario.matrix,
            scenario.horizon,
        )
        probabilities = projection.probabilities
        expected_counts = projection.expected_counts
    else:
        probabilities = project_evolution(
            scenario.initial_vector,
            scenario.matrix,
            scenario.horizon,
        )
        expected_counts = None
    alerts = probabilities[:, 2] > scenario.alert_threshold
    return {
        "scenario": scenario,
        "probabilities": probabilities,
        "expected_counts": expected_counts,
        "probability_congested": probabilities[:, 2].copy(),
        "alerts": alerts,
        "alert_threshold": scenario.alert_threshold,
    }


def compare_segment_forecasts(
    segment_ids: Sequence[str],
    *,
    direction: str | None = None,
    directions: Mapping[str, str] | None = None,
    time_band_start: str,
    initial_distribution: Any,
    horizon: int,
    date_from: Any = None,
    date_to: Any = None,
    use_base_fallback: bool = True,
    database_path: str | Path | None = None,
) -> list[dict[str, Any]]:
    """Compara tramos alternativos con el mismo v0, horizonte y franja."""
    if isinstance(segment_ids, str):
        raise ValidationError("Indique una lista sin tramos duplicados.")
    normalized_ids = []
    for segment_id in segment_ids:
        if not isinstance(segment_id, str) or not segment_id.strip():
            raise ValidationError("Cada identificador de tramo debe ser texto no vacío.")
        normalized_ids.append(segment_id.strip())
    if len(set(normalized_ids)) != len(normalized_ids):
        raise ValidationError("Indique una lista sin tramos duplicados.")
    if len(normalized_ids) < 2:
        raise ValidationError("La comparación requiere al menos dos tramos.")
    initial = validate_initial_vector(initial_distribution)
    steps = validate_horizon(horizon)
    if direction is not None:
        if not isinstance(direction, str) or not direction.strip():
            raise ValidationError("El sentido debe ser texto no vacío.")
        selected_directions = {segment_id: direction.strip() for segment_id in normalized_ids}
    else:
        if directions is None:
            raise ValidationError(
                "Indique un sentido común o un sentido para cada tramo comparado."
            )
        selected_directions = {}
        for segment_id in normalized_ids:
            selected_direction = directions.get(segment_id)
            if not isinstance(selected_direction, str) or not selected_direction.strip():
                raise ValidationError(
                    f"Falta un sentido válido para el tramo {segment_id!r}."
                )
            selected_directions[segment_id] = selected_direction.strip()

    comparison: list[dict[str, Any]] = []
    for segment_id in normalized_ids:
        selected_direction = selected_directions[segment_id]
        estimates = estimate_historical_matrices(
            segment_id=segment_id,
            direction=selected_direction,
            date_from=date_from,
            date_to=date_to,
            time_band_start=time_band_start,
            use_base_fallback=use_base_fallback,
            aggregate_days=True,
            database_path=database_path,
        )
        key = (segment_id, selected_direction, time_band_start)
        estimate = estimates.get(key)
        item: dict[str, Any] = {
            "segment_id": segment_id,
            "direction": selected_direction,
            "matrix": None,
            "transition_counts": None,
            "row_origins": None,
            "probability_congested": None,
            "stationary_congested_proportion": None,
            "stationary_unique": None,
            "stationary_irreducible": None,
            "stationary_aperiodic": None,
            "convergence_guaranteed": None,
            "stationary_explanation": None,
            "difference_from_first": None,
            "status": "sin_datos",
        }
        if estimate is not None:
            item["row_origins"] = estimate.row_origins
            item["transition_counts"] = estimate.counts
            item["matrix"] = estimate.matrix
            if estimate.matrix is None:
                item["status"] = "estimacion_pendiente"
            else:
                projected = project_distribution(initial, estimate.matrix, steps)
                stationary = analyze_stationarity(estimate.matrix)
                item.update(
                    {
                        "probability_congested": float(projected[2]),
                        "stationary_congested_proportion": (
                            stationary.congested_proportion
                        ),
                        "stationary_unique": (
                            stationary.unique_stationary_distribution
                        ),
                        "stationary_irreducible": stationary.irreducible,
                        "stationary_aperiodic": stationary.aperiodic,
                        "convergence_guaranteed": (
                            stationary.convergence_guaranteed_from_any_initial_state
                        ),
                        "stationary_explanation": stationary.explanation,
                        "status": "calculado",
                    }
                )
        comparison.append(item)

    reference = next(
        (item for item in comparison if item["probability_congested"] is not None),
        None,
    )
    if reference is not None:
        for item in comparison:
            if item["probability_congested"] is not None:
                item["difference_from_first"] = (
                    item["probability_congested"]
                    - reference["probability_congested"]
                )
    return comparison
