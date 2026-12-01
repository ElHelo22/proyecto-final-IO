"""Consulta filtrada del historial de mediciones."""

import sqlite3

import pandas as pd
import plotly.express as px
import streamlit as st

from services.exceptions import ServiceError
from services.measurements import list_measurements, list_segments
from ui.components import (
    STATE_COLORS,
    STATE_LABELS,
    STATE_ORDER,
    display_measurements,
    full_width_plotly_chart,
    friendly_error,
    setup_page,
    state_legend,
)

setup_page("Historial", "📚")
st.title("Historial de mediciones")
st.caption("Explore las observaciones por tramo, sentido, jornada y franja.")
state_legend()

try:
    segments = list_segments()
    all_rows = list_measurements()
except Exception as error:
    friendly_error(error)
    st.stop()

segment_ids = ["Todos"] + [segment["segment_id"] for segment in segments]
directions = ["Todos"] + sorted({row["direction"] for row in all_rows})
bands = ["Todas"] + sorted({row["time_band_start"] for row in all_rows})

with st.form("history_filters"):
    columns = st.columns(5)
    with columns[0]:
        selected_segment = st.selectbox("Tramo", segment_ids)
    with columns[1]:
        selected_direction = st.selectbox("Sentido", directions)
    with columns[2]:
        selected_band = st.selectbox("Franja", bands)
    with columns[3]:
        date_from = st.date_input("Desde", value=None)
    with columns[4]:
        date_to = st.date_input("Hasta", value=None)
    filter_submitted = st.form_submit_button("Aplicar filtros")

if "history_filters_applied" not in st.session_state:
    st.session_state.history_filters_applied = False
if filter_submitted:
    st.session_state.history_filters_applied = True

if not st.session_state.history_filters_applied:
    st.info("Seleccione filtros y presione «Aplicar filtros» para consultar el historial.")
    st.stop()

try:
    results = list_measurements(
        segment_id=None if selected_segment == "Todos" else selected_segment,
        direction=None if selected_direction == "Todos" else selected_direction,
        time_band_start=None if selected_band == "Todas" else selected_band,
        date_from=date_from,
        date_to=date_to,
    )
except (ServiceError, sqlite3.Error, ValueError) as error:
    friendly_error(error)
    st.stop()

if not results:
    st.warning("No hay mediciones para los filtros seleccionados.")
    st.stop()

st.markdown(f"**{len(results)} mediciones encontradas**")
display_measurements(results)

data = pd.DataFrame(results)
data["Estado"] = data["state"].map(
    lambda state: f"{state} · {STATE_LABELS[state]}"
)
data["Origen"] = data["data_origin"].map(
    {"sintetico": "Sintético", "real_anonimizado": "Real anonimizado"}
)
chart_left, chart_right = st.columns(2)
with chart_left:
    st.subheader("Clasificaciones del historial")
    counts = (
        data["state"]
        .value_counts()
        .reindex(STATE_ORDER, fill_value=0)
        .rename_axis("Estado")
        .reset_index(name="Mediciones")
    )
    counts["Nivel"] = counts["Estado"].map(STATE_LABELS)
    chart = px.bar(
        counts,
        x="Nivel",
        y="Mediciones",
        color="Estado",
        category_orders={"Estado": list(STATE_ORDER)},
        color_discrete_map=STATE_COLORS,
        text="Mediciones",
    )
    chart.update_layout(showlegend=False, xaxis_title="", yaxis_title="Mediciones")
    full_width_plotly_chart(chart)
with chart_right:
    st.subheader("Origen de las mediciones")
    origin_counts = data.groupby("Origen").size().reset_index(name="Mediciones")
    chart = px.pie(
        origin_counts,
        names="Origen",
        values="Mediciones",
        color="Origen",
        color_discrete_map={
            "Sintético": "#8250df",
            "Real anonimizado": "#0969da",
        },
        hole=0.45,
    )
    full_width_plotly_chart(chart)
