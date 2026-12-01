"""Comparación de tramos alternativos en condiciones equivalentes."""

import sqlite3

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from services.analysis import compare_segment_forecasts
from services.exceptions import ServiceError
from services.measurements import list_measurements, list_segments
from ui.components import (
    STATE_COLORS,
    STATE_LABELS,
    full_width_dataframe,
    full_width_plotly_chart,
    friendly_error,
    setup_page,
)

setup_page("Comparación de tramos", "🛣️")
st.title("Comparación de tramos alternativos")
st.caption("Se comparan las probabilidades con la misma distribución inicial y horizonte.")

try:
    segments = list_segments()
    measurements = list_measurements()
except Exception as error:
    friendly_error(error)
    st.stop()

if len(segments) < 2:
    st.info("Se necesitan al menos dos tramos registrados para compararlos.")
    st.stop()

segment_by_id = {segment["segment_id"]: segment for segment in segments}
selected_segments = st.multiselect(
    "Tramos a comparar",
    list(segment_by_id),
    default=list(segment_by_id)[:2],
    format_func=lambda identifier: (
        f"{segment_by_id[identifier]['name']} ({identifier})"
    ),
)

directions_by_segment = {}
for segment_id in selected_segments:
    options = sorted(
        {
            row["direction"]
            for row in measurements
            if row["segment_id"] == segment_id
        }
    )
    if options:
        directions_by_segment[segment_id] = st.selectbox(
            f"Sentido · {segment_by_id[segment_id]['name']}",
            options,
            key=f"comparison_direction_{segment_id}",
        )
    else:
        st.warning(f"El tramo {segment_id} no tiene mediciones.")

available_bands = None
for segment_id, direction in directions_by_segment.items():
    bands = {
        row["time_band_start"]
        for row in measurements
        if row["segment_id"] == segment_id and row["direction"] == direction
    }
    available_bands = bands if available_bands is None else available_bands & bands
if not available_bands:
    st.warning("Los tramos elegidos no comparten franjas con mediciones.")
    st.stop()

band_column, state_column, horizon_column = st.columns(3)
with band_column:
    selected_band = st.selectbox("Franja común", sorted(available_bands))
with state_column:
    initial_state = st.selectbox(
        "Estado inicial común",
        ["L", "M", "C"],
        format_func=lambda state: f"{state} · {STATE_LABELS[state]}",
    )
with horizon_column:
    horizon = st.number_input(
        "Horizonte (transiciones de 15 min)",
        min_value=0,
        max_value=96,
        value=4,
        step=1,
    )

initial_distribution = [
    1.0 if state == initial_state else 0.0 for state in ("L", "M", "C")
]
date_columns = st.columns(2)
with date_columns[0]:
    date_from = st.date_input("Desde (opcional)", value=None, key="compare_date_from")
with date_columns[1]:
    date_to = st.date_input("Hasta (opcional)", value=None, key="compare_date_to")

if st.button("Comparar tramos", type="primary"):
    if len(selected_segments) < 2:
        st.error("Seleccione al menos dos tramos.")
    elif len(directions_by_segment) != len(selected_segments):
        st.error("Cada tramo debe tener mediciones y un sentido seleccionado.")
    else:
        try:
            results = compare_segment_forecasts(
                selected_segments,
                directions=directions_by_segment,
                time_band_start=selected_band,
                initial_distribution=initial_distribution,
                horizon=int(horizon),
                date_from=date_from,
                date_to=date_to,
                use_base_fallback=True,
            )
            usable = [result for result in results if result["status"] == "calculado"]
            if not usable:
                st.warning("No hay matrices completas para comparar.")
            else:
                table_rows = []
                for result in results:
                    if result["status"] != "calculado":
                        table_rows.append(
                            {
                                "Tramo": result["segment_id"],
                                "Sentido": result["direction"],
                                "P(C) al horizonte": "No disponible",
                                "π_C": "No disponible",
                                "Procedencia": ", ".join(result["row_origins"] or []),
                                "Estado": result["status"],
                            }
                        )
                        continue
                    stationary_label = (
                        f"{result['stationary_congested_proportion']:.1%}"
                        if result["stationary_unique"]
                        else (
                            f"{result['stationary_congested_proportion']:.1%} "
                            "(representante; no única)"
                        )
                    )
                    table_rows.append(
                        {
                            "Tramo": result["segment_id"],
                            "Sentido": result["direction"],
                            "P(C) al horizonte": f"{result['probability_congested']:.1%}",
                            "π_C": stationary_label,
                            "Diferencia P(C)": (
                                f"{result['difference_from_first']:+.1%}"
                                if result["difference_from_first"] is not None
                                else "—"
                            ),
                            "Procedencia": ", ".join(result["row_origins"]),
                            "Estado": "Calculado",
                        }
                    )
                full_width_dataframe(
                    pd.DataFrame(table_rows),
                    hide_index=True,
                )

                chart = go.Figure()
                chart.add_trace(
                    go.Bar(
                        name=f"P(C) en h={int(horizon)}",
                        x=[row["segment_id"] for row in usable],
                        y=[row["probability_congested"] for row in usable],
                        marker_color=STATE_COLORS["C"],
                    )
                )
                chart.add_trace(
                    go.Bar(
                        name="π_C (proporción estacionaria)",
                        x=[row["segment_id"] for row in usable],
                        y=[row["stationary_congested_proportion"] for row in usable],
                        marker_color="#8250df",
                    )
                )
                chart.update_layout(
                    barmode="group",
                    yaxis={"title": "Probabilidad / proporción", "tickformat": ".0%", "range": [0, 1]},
                    xaxis_title="Tramo",
                    height=380,
                )
                full_width_plotly_chart(chart)
                for result in usable:
                    st.caption(
                        f"{result['segment_id']} · {result['direction']}: "
                        f"{result['stationary_explanation']}"
                    )
        except (ServiceError, sqlite3.Error, ValueError) as error:
            friendly_error(error)
