"""Teste rápido da janela, sem tela de verdade (modo offscreen do Qt)."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtGui import QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from tico.brain import State  # noqa: E402
from tico.sprite import draw_bubble, draw_tico  # noqa: E402
from tico.window import TicoWindow  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.mark.parametrize("state", list(State))
@pytest.mark.parametrize("direction", [1, -1])
def test_draws_every_state(app, state, direction) -> None:
    img = QImage(200, 200, QImage.Format.Format_ARGB32)
    p = QPainter(img)
    draw_tico(p, state, direction, t=1.23)
    draw_bubble(p, "Oi!", 200)
    p.end()


def test_window_ticks(app, tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("TICO_HOME", str(tmp_path))
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    w = TicoWindow()
    w.show()
    for _ in range(10):
        w._tick()
    w.brain.on_click()
    w._tick()
    w.close()


def test_chat_window_offline_roundtrip(app, tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("TICO_HOME", str(tmp_path))
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    w = TicoWindow()
    w.show()
    w.open_chat()
    assert w.chat_window.isVisible()
    w._tick()
    assert w.brain.stay_still
    w.chat_window.input.setText("oi Tico")
    w.chat_window._send()
    w._executor.shutdown(wait=True)
    for _ in range(20):
        app.processEvents()
    text = w.chat_window.history.toPlainText()
    assert "oi Tico" in text
    assert text.count("Tico:") >= 2  # saudação + resposta
    assert w.chat_window.input.isEnabled()
    w.chat_window.hide()
    w.close()


def test_chat_text_is_white_whatever_the_theme(app) -> None:
    from tico.chat_window import TEXT, ChatWindow

    cw = ChatWindow()
    cw.add_tico("Oi!")
    assert TEXT in cw.history.toHtml().lower() or "#ffffff" in cw.history.toHtml().lower()
    assert cw.input.palette().color(cw.input.palette().ColorRole.Text).name() == TEXT


def test_settings_dialog_switches_provider(app, tmp_path, monkeypatch) -> None:
    from tico.config import Config
    from tico.settings_dialog import SettingsDialog

    monkeypatch.setenv("TICO_HOME", str(tmp_path))
    cfg = Config()
    dialog = SettingsDialog(cfg)
    assert dialog.model.text() == "claude-haiku-5-5"
    assert not dialog.base_url.isEnabled()

    dialog.provider.setCurrentIndex(dialog.provider.findData("ollama"))
    assert dialog.base_url.text() == "http://localhost:11434/v1"
    assert dialog.model.text() == "llama3.2"  # trocou o modelo de exemplo

    dialog.provider.setCurrentIndex(dialog.provider.findData("openai"))
    assert dialog.base_url.text() == "https://api.openai.com/v1"
    assert dialog.model.text() == ""  # OpenAI: o usuário escolhe o modelo
    dialog.model.setText("meu-modelo")
    dialog.api_key.setText("k")
    dialog.apply_to(cfg)
    assert cfg.provider == "openai"
    assert cfg.model == "meu-modelo"
    assert cfg.base_url == "https://api.openai.com/v1"
    assert cfg.api_key == "k"
