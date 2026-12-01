"""Consulta, edición y persistencia de matrices de escenario."""

import sqlite3

import numpy as np
import pandas as pd
import streamlit as st

from core.markov import get_base_matrix
from services.analysis import forecast_saved_scenario
from services.exceptions import ServiceError
from services.measurements import list_segments
from services.scenarios import (
    create_scenario,
    list_scenarios,
    update_scenario,
)
from services.settings import get_settings
from ui.components import (
    STATE_LABELS,
    flash_success,
    forecast_frame,
    full_width_dataframe,
    friendly_error,
    render_forecast_chart,
    render_matrix,
    setup_page,
)

setup_page("Escenarios", "🧪")
st.title("Matrices y escenarios")
st.caption(
    "La matriz base se presenta como solo lectura. Cada escenario conserva una copia independiente."
)

try:
    base_matrix = np.asarray(get_base_matrix(), dtype=float)
    saved_scenarios = list_scenarios()
    segments = list_segments()
    settings = get_settings()
except Exception as error:
    friendly_error(error)
    st.stop()

render_matrix(base_matrix, title="Matriz base · filas y columnas en orden L, M, C")
st.caption(
    "Cada fila debe sumar 1. Las probabilidades se expresan entre 0 y 1; "
    "la matriz base no se modifica al guardar escenarios."
)

scenario_map = {
    f"{scenario.name} (#{scenario.scenario_id})": scenario
    for scenario in saved_scenarios
}
scenario_labels = ["Nueva matriz"] + list(scenario_map)
selected_label = st.selectbox("Escenario guardado para recuperar o editar", scenario_labels)
selected_scenario = scenario_map.get(selected_label)


def _set_matrix_editor(matrix) -> None:
    for row_index in range(3):
        for column_index in range(3):
            st.session_state[f"scenario_matrix_{row_index}_{column_index}"] = float(
                matrix[row_index][column_index]
            )


if st.button("Cargar matriz base en el editor"):
    _set_matrix_editor(base_matrix)
    st.session_state["editing_scenario_id"] = None
    st.session_state["scenario_name"] = ""
    st.session_state["scenario_description"] = ""
    st.session_state["scenario_initial_mode"] = "estado_unico"
    st.session_state["scenario_initial_mode_label"] = "Estado único"
    st.session_state["scenario_initial_state"] = "C"
    st.session_state["scenario_horizon"] = 4
    st.session_state["scenario_alert_threshold"] = settings.alert_threshold
    st.rerun()

if st.button("Aplicar demostración: transferir 0,12 de C→C a C→M"):
    demonstration = base_matrix.copy()
    demonstration[2, 2] -= 0.12
    demonstration[2, 1] += 0.12
    _set_matrix_editor(demonstration)
    st.session_state["editing_scenario_id"] = None
    st.session_state["scenario_name"] = "Demostración C a M"
    st.session_state["scenario_initial_mode"] = "estado_unico"
    st.session_state["scenario_initial_mode_label"] = "Estado único"
    st.session_state["scenario_initial_state"] = "C"
    st.session_state["scenario_horizon"] = 4
    st.rerun()

load_column, forecast_column = st.columns(2)
with load_column:
    if selected_scenario and st.button("Cargar escenario seleccionado al editor"):
        _set_matrix_editor(selected_scenario.matrix)
        st.session_state["editing_scenario_id"] = selected_scenario.scenario_id
        st.session_state["scenario_name"] = selected_scenario.name
        st.session_state["scenario_description"] = selected_scenario.description
        st.session_state["scenario_initial_mode"] = selected_scenario.initialization_mode
        st.session_state["scenario_initial_mode_label"] = next(
            label
            for label, mode in {
                "Estado único": "estado_unico",
                "Distribución ingresada": "distribucion",
                "Conteo de tramos": "conteo_tramos",
            }.items()
            if mode == selected_scenario.initialization_mode
        )
        if selected_scenario.initialization_mode == "estado_unico":
            state_index = int(np.argmax(selected_scenario.initial_vector))
            st.session_state["scenario_initial_state"] = ("L", "M", "C")[state_index]
        else:
            for index, value in enumerate(selected_scenario.initial_vector):
                st.session_state[f"scenario_initial_{index}"] = value
        st.session_state["scenario_horizon"] = selected_scenario.horizon
        st.session_state["scenario_alert_threshold"] = selected_scenario.alert_threshold
        st.session_state["scenario_segments"] = list(
            selected_scenario.analyzed_segment_ids
        )
        st.rerun()
with forecast_column:
    if selected_scenario and st.button("Proyectar escenario guardado"):
        st.session_state["forecast_scenario_id"] = selected_scenario.scenario_id

st.divider()
st.subheader("Editor de escenario")
st.text_input("Nombre del escenario", key="scenario_name", placeholder="Ej. Menor congestión en hora pico")
st.text_area("Descripción", key="scenario_description", height=70)

matrix_values = []
matrix_columns = st.columns(3)
for row_index, state in enumerate(("L", "M", "C")):
    with matrix_columns[row_index]:
        st.markdown(f"**Fila {state} · {STATE_LABELS[state]}**")
        row_values = []
        for column_index, destination in enumerate(("L", "M", "C")):
            key = f"scenario_matrix_{row_index}_{column_index}"
            st.session_state.setdefault(key, float(base_matrix[row_index, column_index]))
            row_values.append(
                st.number_input(
                    f"{state} → {destination}",
                    min_value=0.0,
                    max_value=1.0,
                    step=0.01,
                    format="%.2f",
                    key=key,
                )
            )
        matrix_values.append(row_values)
matrix = np.asarray(matrix_values, dtype=float)
row_sums = matrix.sum(axis=1)
st.caption(
    "Suma de filas L, M, C: "
    + " · ".join(f"{value:.4f}" for value in row_sums)
)

mode_options = {
    "Estado único": "estado_unico",
    "Distribución ingresada": "distribucion",
    "Conteo de tramos": "conteo_tramos",
}
st.session_state.setdefault("scenario_initial_mode_label", "Estado único")
mode_label = st.selectbox(
    "Inicialización",
    list(mode_options),
    key="scenario_initial_mode_label",
)
initialization_mode = mode_options[mode_label]
st.session_state["scenario_initial_mode"] = initialization_mode

if initialization_mode == "estado_unico":
    initial_state = st.selectbox(
        "Estado inicial",
        ["L", "M", "C"],
        format_func=lambda state: f"{state} · {STATE_LABELS[state]}",
        key="scenario_initial_state",
    )
    initial_vector = initial_state
elif initialization_mode == "distribucion":
    vector_columns = st.columns(3)
    initial_vector = []
    for index, state in enumerate(("L", "M", "C")):
        key = f"scenario_initial_{index}"
        st.session_state.setdefault(key, [0.0, 0.0, 1.0][index])
        initial_vector.append(
            vector_columns[index].number_input(
            f"P₀({state})",
            min_value=0.0,
            max_value=1.0,
            step=0.05,
            format="%.4f",
            key=key,
            )
        )
    st.caption(f"Suma de v₀: {sum(initial_vector):.6f}; debe ser 1.")
else:
    vector_columns = st.columns(3)
    initial_vector = []
    for index, state in enumerate(("L", "M", "C")):
        key = f"scenario_initial_{index}"
        st.session_state.setdefault(key, [10, 20, 70][index])
        initial_vector.append(
            vector_columns[index].number_input(
            f"Conteo inicial {state}",
            min_value=0,
            max_value=1_000_000,
            step=1,
            key=key,
            )
        )
    st.caption(f"Total inicial: {sum(initial_vector)} tramos; debe ser positivo.")

parameter_columns = st.columns(3)
with parameter_columns[0]:
    st.session_state.setdefault("scenario_horizon", 4)
    horizon = st.number_input(
        "Horizonte h (pasos de 15 min)",
        min_value=0,
        max_value=96,
        step=1,
        key="scenario_horizon",
    )
with parameter_columns[1]:
    st.session_state.setdefault("scenario_alert_threshold", settings.alert_threshold)
    alert_threshold = st.number_input(
        "Umbral de alerta para P(C)",
        min_value=0.01,
        max_value=1.0,
        step=0.01,
        format="%.2f",
        key="scenario_alert_threshold",
    )
with parameter_columns[2]:
    segment_ids = [segment["segment_id"] for segment in segments]
    analyzed_segments = st.multiselect(
        "Tramos analizados",
        segment_ids,
        key="scenario_segments",
    )

editing_scenario_id = st.session_state.get("editing_scenario_id")
save_column, update_column = st.columns(2)
with save_column:
    if st.button("Guardar como nuevo escenario", type="primary"):
        try:
            scenario = create_scenario(
                name=st.session_state.get("scenario_name", ""),
                description=st.session_state.get("scenario_description", ""),
                matrix=matrix,
                initial_vector=initial_vector,
                initialization_mode=initialization_mode,
                horizon=int(horizon),
                alert_threshold=alert_threshold,
                analyzed_segment_ids=analyzed_segments,
            )
            st.session_state["editing_scenario_id"] = scenario.scenario_id
            flash_success(f"Escenario guardado con identificador #{scenario.scenario_id}.")
        except (ServiceError, sqlite3.Error, ValueError) as error:
            friendly_error(error)
with update_column:
    if st.button(
        "Actualizar escenario cargado",
        disabled=editing_scenario_id is None,
    ):
        try:
            scenario = update_scenario(
                editing_scenario_id,
                name=st.session_state.get("scenario_name", ""),
                description=st.session_state.get("scenario_description", ""),
                matrix=matrix,
                initial_vector=initial_vector,
                initialization_mode=initialization_mode,
                horizon=int(horizon),
                alert_threshold=alert_threshold,
                analyzed_segment_ids=analyzed_segments,
            )
            flash_success(f"Escenario #{scenario.scenario_id} actualizado.")
        except (ServiceError, sqlite3.Error, ValueError) as error:
            friendly_error(error)

if st.session_state.get("forecast_scenario_id"):
    st.divider()
    try:
        forecast = forecast_saved_scenario(st.session_state["forecast_scenario_id"])
        scenario = forecast["scenario"]
        st.subheader(f"Pronóstico guardado · {scenario.name}")
        if any(forecast["alerts"]):
            st.warning(
                f"P(C) supera el umbral guardado de {forecast['alert_threshold']:.1%} "
                "en uno o más pasos."
            )
        else:
            st.success("El escenario no supera su umbral de alerta.")
        render_forecast_chart(forecast["probabilities"], alerts=forecast["alerts"])
        table = forecast_frame(forecast["probabilities"], alerts=forecast["alerts"])
        if forecast["expected_counts"] is not None:
            table["Conteo esperado L"] = forecast["expected_counts"][:, 0]
            table["Conteo esperado M"] = forecast["expected_counts"][:, 1]
            table["Conteo esperado C"] = forecast["expected_counts"][:, 2]
        full_width_dataframe(table, hide_index=True)
    except (ServiceError, sqlite3.Error, ValueError) as error:
        friendly_error(error)

st.divider()
st.subheader("Escenarios persistidos")
if not saved_scenarios:
    st.info("Todavía no hay escenarios guardados.")
else:
    scenario_rows = [
        {
            "ID": scenario.scenario_id,
            "Nombre": scenario.name,
            "Modo inicial": scenario.initialization_mode,
            "Horizonte": f"{scenario.horizon} pasos ({scenario.horizon * 15} min)",
            "Umbral P(C)": f"{scenario.alert_threshold:.1%}",
            "Tramos": ", ".join(scenario.analyzed_segment_ids) or "—",
            "Actualizado": scenario.updated_at,
        }
        for scenario in saved_scenarios
    ]
    full_width_dataframe(pd.DataFrame(scenario_rows), hide_index=True)
