"""Registro y administración de tramos y mediciones."""

from datetime import date
import sqlite3

import streamlit as st

from services.exceptions import ServiceError
from services.measurements import (
    create_measurement,
    create_segment,
    delete_measurement,
    list_measurements,
    list_segments,
    update_measurement,
    update_segment,
)
from ui.components import display_measurements, flash_success, friendly_error, setup_page

setup_page("Mediciones", "📝")
st.title("Mediciones")
st.caption("Registre tiempos de recorrido; el sistema deriva la franja y clasifica el estado.")

try:
    segments = list_segments()
    all_measurements = list_measurements()
except Exception as error:
    friendly_error(error)
    st.stop()

with st.expander("Administrar tramos", expanded=not segments):
    st.markdown("Los tramos representan segmentos viales; el sentido se registra en cada medición.")
    add_column, edit_column = st.columns(2)
    with add_column:
        st.markdown("**Registrar tramo**")
        with st.form("create_segment_form", clear_on_submit=True):
            new_segment_id = st.text_input("Identificador", placeholder="TR-003")
            new_segment_name = st.text_input("Nombre", placeholder="Avenida de ejemplo")
            new_segment_description = st.text_area("Descripción", height=80)
            create_segment_submitted = st.form_submit_button("Guardar tramo")
        if create_segment_submitted:
            try:
                created = create_segment(
                    new_segment_id,
                    new_segment_name,
                    new_segment_description,
                )
                flash_success(f"Tramo {created['segment_id']} guardado.")
            except (ServiceError, sqlite3.Error, ValueError) as error:
                friendly_error(error)
    with edit_column:
        st.markdown("**Editar tramo**")
        if segments:
            segment_ids = [segment["segment_id"] for segment in segments]
            selected_segment_id = st.selectbox(
                "Tramo que se editará",
                segment_ids,
                format_func=lambda identifier: next(
                    f"{segment['name']} ({identifier})"
                    for segment in segments
                    if segment["segment_id"] == identifier
                ),
                key="segment_to_edit",
            )
            selected_segment = next(
                segment for segment in segments if segment["segment_id"] == selected_segment_id
            )
            with st.form(f"edit_segment_{selected_segment_id}"):
                edited_segment_name = st.text_input(
                    "Nombre actualizado",
                    value=selected_segment["name"],
                )
                edited_segment_description = st.text_area(
                    "Descripción actualizada",
                    value=selected_segment["description"],
                    height=80,
                )
                edit_segment_submitted = st.form_submit_button("Actualizar tramo")
            if edit_segment_submitted:
                try:
                    update_segment(
                        selected_segment_id,
                        name=edited_segment_name,
                        description=edited_segment_description,
                    )
                    flash_success("Tramo actualizado.")
                except (ServiceError, sqlite3.Error, ValueError) as error:
                    friendly_error(error)
        else:
            st.info("Registre un tramo antes de editarlo.")

segments = list_segments()
all_measurements = list_measurements()
if segments:
    st.subheader("Registrar medición")
    segment_labels = {
        segment["segment_id"]: f"{segment['name']} ({segment['segment_id']})"
        for segment in segments
    }
    with st.form("create_measurement_form", clear_on_submit=True):
        first, second, third = st.columns(3)
        with first:
            segment_id = st.selectbox(
                "Tramo",
                list(segment_labels),
                format_func=lambda identifier: segment_labels[identifier],
            )
            direction = st.text_input("Sentido", placeholder="Norte, Este, sentido centro…")
        with second:
            measurement_date = st.date_input("Jornada", value=date.today())
            interval_start = st.selectbox(
                "Inicio del intervalo",
                [f"{hour:02d}:{minute:02d}" for hour in range(24) for minute in (0, 15, 30, 45)],
            )
        with third:
            travel_time = st.number_input(
                "Tiempo de recorrido (minutos)",
                min_value=0.01,
                value=5.0,
                step=0.25,
                format="%.2f",
            )
            origin_label = st.selectbox(
                "Origen de los datos",
                ["Real anonimizado", "Sintético · demostración"],
            )
        submitted = st.form_submit_button("Guardar medición", type="primary")
    if submitted:
        try:
            created = create_measurement(
                segment_id,
                direction,
                measurement_date,
                interval_start,
                travel_time,
                data_origin=(
                    "real_anonimizado"
                    if origin_label == "Real anonimizado"
                    else "sintetico"
                ),
            )
            flash_success(
                f"Medición guardada: estado {created['state']} "
                f"(franja {created['time_band_start']})."
            )
        except (ServiceError, sqlite3.Error, ValueError) as error:
            friendly_error(error)
else:
    st.warning("Cree primero un tramo para registrar mediciones.")

st.divider()
st.subheader("Consultar y administrar mediciones")
filter_columns = st.columns([1, 1, 1])
with filter_columns[0]:
    segment_filter_options = ["Todos"] + [segment["segment_id"] for segment in segments]
    segment_filter = st.selectbox("Filtrar por tramo", segment_filter_options)
with filter_columns[1]:
    direction_options = sorted({row["direction"] for row in all_measurements})
    direction_filter_options = ["Todos"] + direction_options
    direction_filter = st.selectbox("Filtrar por sentido", direction_filter_options)
with filter_columns[2]:
    state_filter = st.selectbox(
        "Filtrar por estado",
        ["Todos", "L", "M", "C"],
        format_func=lambda value: {
            "Todos": "Todos",
            "L": "L · Fluido",
            "M": "M · Moderado",
            "C": "C · Congestionado",
        }[value],
    )
try:
    filtered_measurements = list_measurements(
        segment_id=None if segment_filter == "Todos" else segment_filter,
        direction=None if direction_filter == "Todos" else direction_filter,
        state=None if state_filter == "Todos" else state_filter,
    )
    display_measurements(filtered_measurements)
except (ServiceError, sqlite3.Error, ValueError) as error:
    friendly_error(error)

if all_measurements:
    st.markdown("**Editar o eliminar una medición**")
    measurement_by_id = {row["measurement_id"]: row for row in all_measurements}
    selected_measurement_id = st.selectbox(
        "Medición",
        sorted(measurement_by_id, reverse=True),
        format_func=lambda identifier: (
            f"#{identifier} · {measurement_by_id[identifier]['segment_id']} · "
            f"{measurement_by_id[identifier]['measurement_date']} "
            f"{measurement_by_id[identifier]['interval_start']}"
        ),
        key="measurement_to_edit",
    )
    selected_measurement = measurement_by_id[selected_measurement_id]
    with st.expander("Editar medición seleccionada"):
        with st.form(f"edit_measurement_{selected_measurement_id}"):
            edit_columns = st.columns(3)
            with edit_columns[0]:
                edited_segment = st.selectbox(
                    "Tramo",
                    list(segment_labels),
                    index=list(segment_labels).index(selected_measurement["segment_id"]),
                    key=f"edit_segment_{selected_measurement_id}",
                )
                edited_direction = st.text_input(
                    "Sentido",
                    value=selected_measurement["direction"],
                    key=f"edit_direction_{selected_measurement_id}",
                )
            with edit_columns[1]:
                edited_date = st.date_input(
                    "Jornada",
                    value=date.fromisoformat(selected_measurement["measurement_date"]),
                    key=f"edit_date_{selected_measurement_id}",
                )
                interval_options = [
                    f"{hour:02d}:{minute:02d}"
                    for hour in range(24)
                    for minute in (0, 15, 30, 45)
                ]
                edited_interval = st.selectbox(
                    "Inicio",
                    interval_options,
                    index=interval_options.index(selected_measurement["interval_start"]),
                    key=f"edit_interval_{selected_measurement_id}",
                )
            with edit_columns[2]:
                edited_duration = st.number_input(
                    "Tiempo (min)",
                    min_value=0.01,
                    value=float(selected_measurement["travel_time_minutes"]),
                    step=0.25,
                    key=f"edit_duration_{selected_measurement_id}",
                )
                edited_origin_label = st.selectbox(
                    "Origen",
                    ["Real anonimizado", "Sintético · demostración"],
                    index=(
                        1
                        if selected_measurement["data_origin"] == "sintetico"
                        else 0
                    ),
                    key=f"edit_origin_{selected_measurement_id}",
                )
            edit_submitted = st.form_submit_button("Guardar cambios")
        if edit_submitted:
            try:
                updated = update_measurement(
                    selected_measurement_id,
                    segment_id=edited_segment,
                    direction=edited_direction,
                    measurement_date=edited_date,
                    interval_start=edited_interval,
                    travel_time_minutes=edited_duration,
                    data_origin=(
                        "real_anonimizado"
                        if edited_origin_label == "Real anonimizado"
                        else "sintetico"
                    ),
                )
                flash_success(f"Cambios guardados. Estado actualizado: {updated['state']}.")
            except (ServiceError, sqlite3.Error, ValueError) as error:
                friendly_error(error)
    confirm_delete = st.checkbox(
        f"Confirmo eliminar la medición #{selected_measurement_id}",
        key=f"confirm_delete_{selected_measurement_id}",
    )
    if st.button(
        "Eliminar medición seleccionada",
        disabled=not confirm_delete,
        type="secondary",
    ):
        try:
            delete_measurement(selected_measurement_id)
            flash_success("Medición eliminada.")
        except (ServiceError, sqlite3.Error, ValueError) as error:
            friendly_error(error)
else:
    st.info("No hay mediciones registradas todavía.")
