"""Componentes visuales reutilizables para las páginas Streamlit."""

from __future__ import annotations

import inspect
from typing import Any, Sequence

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from ui.bootstrap import ensure_database_ready

STATE_LABELS = {
    "L": "Fluido",
    "M": "Moderado",
    "C": "Congestionado",
}
STATE_COLORS = {
    "L": "#238636",
    "M": "#d29922",
    "C": "#da3633",
}
STATE_ORDER = ("L", "M", "C")


def _stretch_argument(function) -> dict[str, Any]:
    if "width" in inspect.signature(function).parameters:
        return {"width": "stretch"}
    return {"use_container_width": True}


def full_width_dataframe(data: Any, **kwargs: Any) -> Any:
    return st.dataframe(data, **_stretch_argument(st.dataframe), **kwargs)


def full_width_plotly_chart(figure: Any, **kwargs: Any) -> Any:
    return st.plotly_chart(figure, **_stretch_argument(st.plotly_chart), **kwargs)


def setup_page(title: str, icon: str = "🚦") -> None:
    st.set_page_config(page_title=f"{title} | Monitor de Congestión", page_icon=icon, layout="wide")
    ensure_database_ready()
    st.markdown(
        """
        <style>
        .block-container {padding-top: 1.6rem; padding-bottom: 2.5rem;}
        [data-testid="stMetric"] {
            background: #f6f8fa; border: 1px solid #d8dee4;
            padding: 0.9rem 1rem; border-radius: 0.65rem;
        }
        .state-legend {display:flex; gap:1rem; flex-wrap:wrap; margin:.3rem 0 1rem;}
        .state-dot {display:inline-block; width:.75rem; height:.75rem;
            border-radius:50%; margin-right:.35rem;}
        </style>
        """,
        unsafe_allow_html=True,
    )
    st.sidebar.markdown("### 🚦 Monitor urbano")
    st.sidebar.caption("Investigación Operativa II · Equipo 09")
    flash_message = st.session_state.pop("ui_flash_success", None)
    if flash_message:
        st.success(flash_message)


def flash_success(message: str) -> None:
    """Muestra un mensaje de éxito después de refrescar datos de la página."""
    st.session_state["ui_flash_success"] = message
    st.rerun()


def state_legend() -> None:
    items = "".join(
        (
            f'<span><i class="state-dot" style="background:{STATE_COLORS[state]}"></i>'
            f"{state} · {STATE_LABELS[state]}</span>"
        )
        for state in STATE_ORDER
    )
    st.markdown(f'<div class="state-legend">{items}</div>', unsafe_allow_html=True)


def measurement_frame(measurements: Sequence[dict[str, Any]]) -> pd.DataFrame:
    """Prepara etiquetas de presentación, sin alterar los datos persistidos."""
    columns = [
        "measurement_id",
        "segment_id",
        "direction",
        "measurement_date",
        "interval_start",
        "time_band_start",
        "travel_time_minutes",
        "state",
        "data_origin",
    ]
    if not measurements:
        return pd.DataFrame(
            columns=[
                "ID",
                "Tramo",
                "Sentido",
                "Jornada",
                "Inicio",
                "Franja",
                "Recorrido (min)",
                "Estado",
                "Origen",
            ]
        )
    frame = pd.DataFrame(measurements)
    frame = frame[columns].rename(
        columns={
            "measurement_id": "ID",
            "segment_id": "Tramo",
            "direction": "Sentido",
            "measurement_date": "Jornada",
            "interval_start": "Inicio",
            "time_band_start": "Franja",
            "travel_time_minutes": "Recorrido (min)",
            "state": "Estado",
            "data_origin": "Origen",
        }
    )
    frame["Clasificación"] = frame["Estado"].map(
        lambda state: f"{state} · {STATE_LABELS.get(state, state)}"
    )
    frame["Origen"] = frame["Origen"].map(
        {"sintetico": "Sintético · demostración", "real_anonimizado": "Real anonimizado"}
    )
    return frame.drop(columns=["Estado"])


def display_measurements(measurements: Sequence[dict[str, Any]], *, height: int = 380) -> None:
    frame = measurement_frame(measurements)
    full_width_dataframe(frame, hide_index=True, height=height)


def render_matrix(matrix: Any, *, title: str | None = None, counts: bool = False) -> None:
    if title:
        st.markdown(f"**{title}**")
    frame = pd.DataFrame(matrix, index=STATE_ORDER, columns=STATE_ORDER)
    frame.index.name = "Origen \\ Destino"
    if counts:
        full_width_dataframe(frame.astype(int))
    else:
        full_width_dataframe(frame.round(4))


def forecast_frame(
    probabilities: Any,
    *,
    start_time: str = "08:00",
    alerts: Sequence[bool] | None = None,
) -> pd.DataFrame:
    rows = []
    start_hour, start_minute = (int(value) for value in start_time.split(":"))
    for step, values in enumerate(probabilities):
        minute_of_day = (start_hour * 60 + start_minute + 15 * step) % 1440
        time_label = f"{minute_of_day // 60:02d}:{minute_of_day % 60:02d}"
        alert = bool(alerts[step]) if alerts is not None else False
        rows.append(
            {
                "Paso": step,
                "Tiempo": time_label,
                "P(L) · %": float(values[0] * 100),
                "P(M) · %": float(values[1] * 100),
                "P(C) · %": float(values[2] * 100),
                "Alerta": "⚠️ Supera umbral" if alert else "—",
            }
        )
    return pd.DataFrame(rows)


def render_forecast_chart(
    probabilities: Any,
    *,
    start_time: str = "08:00",
    alerts: Sequence[bool] | None = None,
) -> None:
    steps = list(range(len(probabilities)))
    start_hour, start_minute = (int(value) for value in start_time.split(":"))
    labels = []
    for step in steps:
        minute_of_day = (start_hour * 60 + start_minute + 15 * step) % 1440
        labels.append(f"{minute_of_day // 60:02d}:{minute_of_day % 60:02d}")

    figure = go.Figure()
    for index, state in enumerate(STATE_ORDER):
        figure.add_trace(
            go.Scatter(
                x=labels,
                y=[float(row[index]) for row in probabilities],
                name=f"{state} · {STATE_LABELS[state]}",
                mode="lines+markers",
                line={"color": STATE_COLORS[state], "width": 3},
            )
        )
    if alerts is not None and any(alerts):
        alert_steps = [step for step, alert in enumerate(alerts) if alert]
        figure.add_trace(
            go.Scatter(
                x=[labels[step] for step in alert_steps],
                y=[float(probabilities[step][2]) for step in alert_steps],
                name="Alerta de congestión",
                mode="markers",
                marker={"color": "#a40e26", "size": 14, "symbol": "x"},
            )
        )
    figure.update_layout(
        height=390,
        margin={"l": 10, "r": 10, "t": 25, "b": 10},
        xaxis_title="Hora estimada (intervalos de 15 min)",
        yaxis_title="Probabilidad",
        yaxis={"tickformat": ".0%", "range": [0, 1]},
        legend_title="Estado",
        hovermode="x unified",
    )
    full_width_plotly_chart(figure)


def source_label(origins: Sequence[str] | None) -> str:
    if not origins:
        return "Sin estimación histórica"
    labels = {
        "historica": "Histórica",
        "base_respaldo": "Respaldo de matriz base",
        "pendiente": "Pendiente",
    }
    return " + ".join(dict.fromkeys(labels.get(origin, origin) for origin in origins))


def friendly_error(error: Exception) -> None:
    st.error(str(error))
