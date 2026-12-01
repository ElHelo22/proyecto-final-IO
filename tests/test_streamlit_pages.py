from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from services.measurements import list_measurements
from ui.bootstrap import ensure_database_ready

PAGE_SCRIPTS = (
    "app.py",
    "pages/1_Mediciones.py",
    "pages/2_Historial.py",
    "pages/3_Pronostico.py",
    "pages/4_Comparacion.py",
    "pages/5_Escenarios.py",
    "pages/6_Configuracion.py",
)
PROJECT_ROOT = Path(__file__).resolve().parent.parent


@pytest.mark.parametrize("script_path", PAGE_SCRIPTS)
def test_streamlit_page_renders_without_exceptions(
    script_path,
    tmp_path,
    monkeypatch,
):
    database_path = tmp_path / "streamlit-smoke.db"
    monkeypatch.setenv("MONITOR_CONGESTION_DB", str(database_path))
    ensure_database_ready.clear()

    app = AppTest.from_file(PROJECT_ROOT / script_path).run(timeout=30)

    assert not app.exception


def test_measurements_page_submits_a_real_measurement(
    tmp_path,
    monkeypatch,
):
    database_path = tmp_path / "streamlit-measurement.db"
    monkeypatch.setenv("MONITOR_CONGESTION_DB", str(database_path))
    ensure_database_ready.clear()
    app = AppTest.from_file(PROJECT_ROOT / "pages/1_Mediciones.py").run(timeout=30)

    next(widget for widget in app.text_input if widget.label == "Sentido").set_value(
        "Norte"
    )
    next(
        button for button in app.button if button.label == "Guardar medición"
    ).click().run(timeout=30)

    assert not app.exception
    assert any("Medición guardada" in item.value for item in app.success)
    saved = list_measurements(
        segment_id="TR-001",
        direction="Norte",
        data_origin="real_anonimizado",
        database_path=database_path,
    )
    assert saved
