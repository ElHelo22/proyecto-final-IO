"""Panel principal del Monitor de Congestión de Rutas Urbanas."""

import pandas as pd
import plotly.express as px
import streamlit as st

from services.measurements import list_measurements, list_segments
from services.settings import get_settings
from ui.components import (
    STATE_COLORS,
    STATE_LABELS,
    STATE_ORDER,
    full_width_dataframe,
    full_width_plotly_chart,
    setup_page,
    state_legend,
)

setup_page("Panel principal")
st.title("Monitor de Congestión de Rutas Urbanas")
st.caption("Resumen de mediciones y estado reciente de los tramos monitoreados.")
state_legend()

try:
    segments = list_segments()
    measurements = list_measurements()
    settings = get_settings()
except Exception as error:
    st.error(f"No se pudo cargar el panel: {error}")
    st.stop()

measurement_count = len(measurements)
synthetic_count = sum(row["data_origin"] == "sintetico" for row in measurements)
congested_count = sum(row["state"] == "C" for row in measurements)

metric_columns = st.columns(4)
metric_columns[0].metric("Tramos registrados", len(segments))
metric_columns[1].metric("Mediciones", measurement_count)
metric_columns[2].metric("Congestionadas", congested_count)
metric_columns[3].metric(
    "Datos sintéticos",
    f"{synthetic_count}/{measurement_count}" if measurement_count else "0",
)

if synthetic_count:
    st.info(
        f"Este historial incluye {synthetic_count} mediciones sintéticas de demostración; "
        "no representan mediciones reales."
    )
if not measurements:
    st.warning("Todavía no hay mediciones. Registre observaciones desde la sección Mediciones.")
    st.stop()

records = pd.DataFrame(measurements)
records["Jornada"] = pd.to_datetime(records["measurement_date"])
records["Orden"] = records["Jornada"] + pd.to_timedelta(
    records["interval_start"] + ":00"
)
latest = (
    records.sort_values("Orden")
    .groupby(["segment_id", "direction"], as_index=False)
    .tail(1)
    .sort_values(["segment_id", "direction"])
)
latest["Estado de congestión"] = latest["state"].map(
    lambda state: f"{state} · {STATE_LABELS[state]}"
)
latest["Origen"] = latest["data_origin"].map(
    {"sintetico": "Sintético", "real_anonimizado": "Real anonimizado"}
)

left, right = st.columns([1.15, 0.85])
with left:
    st.subheader("Último estado por tramo y sentido")
    full_width_dataframe(
        latest[
            [
                "segment_id",
                "direction",
                "measurement_date",
                "interval_start",
                "travel_time_minutes",
                "Estado de congestión",
                "Origen",
            ]
        ].rename(
            columns={
                "segment_id": "Tramo",
                "direction": "Sentido",
                "measurement_date": "Jornada",
                "interval_start": "Inicio",
                "travel_time_minutes": "Recorrido (min)",
            }
        ),
        hide_index=True,
    )
with right:
    st.subheader("Mediciones por estado")
    state_counts = (
        records["state"]
        .value_counts()
        .reindex(STATE_ORDER, fill_value=0)
        .rename_axis("Estado")
        .reset_index(name="Mediciones")
    )
    state_counts["Nivel"] = state_counts["Estado"].map(STATE_LABELS)
    figure = px.bar(
        state_counts,
        x="Nivel",
        y="Mediciones",
        color="Estado",
        category_orders={"Estado": list(STATE_ORDER)},
        color_discrete_map=STATE_COLORS,
        text="Mediciones",
    )
    figure.update_layout(
        height=340,
        showlegend=False,
        xaxis_title="",
        yaxis_title="Cantidad de mediciones",
        margin={"l": 5, "r": 5, "t": 15, "b": 5},
    )
    full_width_plotly_chart(figure)

st.caption(
    f"Modelo: un paso cada {settings.interval_minutes} minutos · "
    f"Franja configurada: {settings.time_band_duration_minutes} minutos · "
    f"Umbral de alerta: {settings.alert_threshold:.0%}."
)
