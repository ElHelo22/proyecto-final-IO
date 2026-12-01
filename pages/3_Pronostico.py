"""Pronóstico por intervalo y avisos de congestión."""

import sqlite3

import pandas as pd
import streamlit as st

from core.markov import get_base_matrix
from services.analysis import estimate_historical_matrices, forecast_distribution
from services.exceptions import ServiceError
from services.measurements import list_measurements, list_segments
from services.scenarios import list_scenarios
from services.settings import get_settings
from ui.components import (
    STATE_LABELS,
    forecast_frame,
    full_width_dataframe,
    friendly_error,
    render_forecast_chart,
    render_matrix,
    setup_page,
)

setup_page("Pronóstico y alertas", "🔮")
st.title("Pronóstico por intervalo")
st.caption("Resultados esperados del modelo para pasos de 15 minutos; no son mediciones reales.")

try:
    segments = list_segments()
    all_measurements = list_measurements()
    settings = get_settings()
    scenarios = list_scenarios()
except Exception as error:
    friendly_error(error)
    st.stop()

if not segments:
    st.warning("Registre un tramo antes de generar un pronóstico.")
    st.stop()

segment_map = {segment["segment_id"]: segment for segment in segments}
selected_segment = st.selectbox(
    "Tramo",
    list(segment_map),
    format_func=lambda identifier: (
        f"{segment_map[identifier]['name']} ({identifier})"
    ),
)
segment_rows = [
    row for row in all_measurements if row["segment_id"] == selected_segment
]
directions = sorted({row["direction"] for row in segment_rows})
if not directions:
    st.info("Este tramo todavía no tiene mediciones; puede proyectar con la matriz base.")
    directions = ["Sin mediciones"]
selected_direction = st.selectbox("Sentido", directions)
direction_rows = [
    row for row in segment_rows if row["direction"] == selected_direction
]
bands = sorted({row["time_band_start"] for row in direction_rows})
if not bands:
    bands = ["08:00"]
selected_band = st.selectbox("Franja horaria", bands)

matrix_sources = ["Matriz base", "Matriz histórica", "Histórica + respaldo base"]
if scenarios:
    matrix_sources.append("Matriz de escenario guardado")
matrix_source = st.selectbox("Matriz de transición", matrix_sources)

scenario_by_label = {
    f"{scenario.name} (#{scenario.scenario_id})": scenario
    for scenario in scenarios
}
if matrix_source == "Matriz de escenario guardado":
    scenario_label = st.selectbox("Escenario", list(scenario_by_label))
    selected_scenario = scenario_by_label[scenario_label]
else:
    selected_scenario = None

settings_columns = st.columns(3)
with settings_columns[0]:
    initial_state = st.selectbox(
        "Estado inicial",
        ["L", "M", "C"],
        format_func=lambda state: f"{state} · {STATE_LABELS[state]}",
    )
with settings_columns[1]:
    horizon = st.number_input(
        "Horizonte (transiciones de 15 min)",
        min_value=0,
        max_value=96,
        value=4,
        step=1,
    )
with settings_columns[2]:
    start_time = st.selectbox(
        "Hora inicial",
        [f"{hour:02d}:{minute:02d}" for hour in range(24) for minute in (0, 15, 30, 45)],
    )

initial_vector = [1.0 if state == initial_state else 0.0 for state in ("L", "M", "C")]
selected_matrix = None
matrix_origin = "Matriz base"
try:
    if matrix_source == "Matriz base":
        selected_matrix = get_base_matrix()
    elif matrix_source == "Matriz de escenario guardado":
        selected_matrix = selected_scenario.matrix
        matrix_origin = f"Escenario: {selected_scenario.name}"
    else:
        estimates = estimate_historical_matrices(
            segment_id=selected_segment,
            direction=selected_direction if selected_direction != "Sin mediciones" else None,
            time_band_start=selected_band,
            use_base_fallback=matrix_source == "Histórica + respaldo base",
        )
        estimate = estimates.get(
            (selected_segment, selected_direction, selected_band)
        )
        if estimate is None:
            st.warning("No hay observaciones para estimar una matriz en este alcance.")
        elif estimate.matrix is None:
            st.warning(
                "La matriz histórica está incompleta. Filas pendientes: "
                f"{', '.join(estimate.pending_rows)}. Elija «Histórica + respaldo base» "
                "para completar únicamente esas filas."
            )
            render_matrix(estimate.counts, title="Conteos históricos nᵢⱼ", counts=True)
        else:
            selected_matrix = estimate.matrix
            matrix_origin = "Matriz histórica con filas identificadas"
            render_matrix(estimate.counts, title="Conteos históricos nᵢⱼ", counts=True)
            st.caption(
                "Procedencia por fila L, M, C: "
                + ", ".join(estimate.row_origins)
            )
    if selected_matrix is not None:
        render_matrix(selected_matrix, title=f"Matriz utilizada · {matrix_origin}")
        forecast = forecast_distribution(
            initial_vector,
            selected_matrix,
            int(horizon),
        )
        end_probability = float(forecast["probability_congested"][-1])
        metric_column, threshold_column = st.columns(2)
        metric_column.metric(
            f"Probabilidad esperada de C en h={int(horizon)}",
            f"{end_probability:.1%}",
        )
        threshold_column.metric("Umbral de alerta", f"{forecast['alert_threshold']:.1%}")

        alert_steps = [
            index for index, is_alert in enumerate(forecast["alerts"]) if is_alert
        ]
        if alert_steps:
            first_alert = alert_steps[0]
            st.warning(
                f"Alerta: P(C) supera el umbral en {len(alert_steps)} paso(s). "
                f"Primer aviso en h={first_alert}."
            )
        else:
            st.success("Ningún paso del horizonte supera el umbral de alerta.")

        render_forecast_chart(
            forecast["probabilities"],
            start_time=start_time,
            alerts=forecast["alerts"],
        )
        st.subheader("Evolución de probabilidades")
        st.caption("Valores expresados en porcentaje. Cada fila es un estado esperado, no un conteo.")
        full_width_dataframe(
            forecast_frame(
                forecast["probabilities"],
                start_time=start_time,
                alerts=forecast["alerts"],
            ),
            hide_index=True,
        )
except (ServiceError, sqlite3.Error, ValueError) as error:
    friendly_error(error)
