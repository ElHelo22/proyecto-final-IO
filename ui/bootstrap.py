"""Preparación de la base SQLite al iniciar la aplicación Streamlit."""

import streamlit as st

from database.initialize import initialize_database


@st.cache_resource
def ensure_database_ready() -> dict[str, int]:
    """Inicializa el esquema y siembra la demostración sin duplicar datos."""
    return initialize_database(seed_demo=True)
