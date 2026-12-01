"""Configuración de umbrales y franjas horarias."""

import sqlite3

import streamlit as st

from services.exceptions import ServiceError
from services.settings import (
    FIXED_INTERVAL_MINUTES,
    get_settings,
    update_settings,
)
from ui.components import flash_success, friendly_error, setup_page

setup_page("Configuración", "⚙️")
st.title("Configuración")
st.caption("Ajustes persistentes del sistema. El intervalo de Markov permanece fijo en 15 minutos.")

try:
    settings = get_settings()
except Exception as error:
    friendly_error(error)
    st.stop()

st.metric("Intervalo de medición", f"{FIXED_INTERVAL_MINUTES} minutos")
st.info(
    "La duración de franja puede cambiar; al hacerlo, las franjas de las "
    "mediciones existentes se recalculan desde su hora de inicio. No se eliminan datos."
)

valid_durations = [
    duration
    for duration in (15, 30, 45, 60, 90, 120, 180, 240, 360, 480, 720, 1440)
    if 1440 % duration == 0
]
with st.form("system_settings_form"):
    duration = st.selectbox(
        "Duración de franja",
        valid_durations,
        index=valid_durations.index(settings.time_band_duration_minutes),
        format_func=lambda minutes: (
            "24 horas" if minutes == 1440 else f"{minutes} minutos"
        ),
    )
    threshold = st.slider(
        "Umbral de alerta para la probabilidad de C",
        min_value=0.01,
        max_value=1.0,
        value=float(settings.alert_threshold),
        step=0.01,
        format="%.2f",
        help="Se muestra alerta cuando P(C) es estrictamente mayor que este valor.",
    )
    save = st.form_submit_button("Guardar configuración", type="primary")

if save:
    try:
        updated = update_settings(
            time_band_duration_minutes=int(duration),
            alert_threshold=float(threshold),
        )
        flash_success(
            f"Configuración guardada: franja de {updated.time_band_duration_minutes} min, "
            f"umbral {updated.alert_threshold:.0%}."
        )
    except (ServiceError, sqlite3.Error, ValueError) as error:
        friendly_error(error)

st.subheader("Configuración vigente")
st.write(
    f"- Paso del modelo: **{settings.interval_minutes} minutos**\n"
    f"- Franja horaria: **{settings.time_band_duration_minutes} minutos**\n"
    f"- Umbral de alerta: **{settings.alert_threshold:.1%}**"
)
