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


def test_memory_dialog_lists_and_forgets(app, tmp_path, monkeypatch) -> None:
    from tico.memory import Memory
    from tico.memory_dialog import MemoryDialog

    monkeypatch.setenv("TICO_HOME", str(tmp_path))
    memory = Memory()
    memory.add_fact("Gosta de pizza")
    memory.add_fact("Tem um gato")
    memory.log("voce", "<b>oi</b>")
    dialog = MemoryDialog(memory, True)
    assert dialog.facts.count() == 2
    assert "&lt;b&gt;" in dialog.log.toHtml() or "<b>oi</b>" in dialog.log.toPlainText()
    dialog.facts.item(0).setSelected(True)
    dialog._forget_selected()
    assert [f.text for f in memory.facts()] == ["Tem um gato"]
    memory.close()


def test_window_restores_mood_between_runs(app, tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("TICO_HOME", str(tmp_path))
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    w = TicoWindow()
    assert w.away_seconds is None
    w.brain.mood.hunger = 0.77
    w.save_mood()
    w.memory.close()
    w.close()

    w2 = TicoWindow()
    assert w2.away_seconds is not None
    assert w2.brain.mood.hunger == pytest.approx(0.77, abs=0.01)
    assert "Oi de novo" in w2.welcome()
    w2.memory.close()
    w2.close()


def test_icon_has_the_mouse(app, tmp_path) -> None:
    from tico.icon import app_icon, icon_image, save_ico

    img = icon_image(64)
    assert img.width() == 64
    assert img.pixelColor(32, 32).alpha() > 0  # o ratinho está no meio
    assert img.pixelColor(0, 0).alpha() == 0  # o canto é transparente
    assert not app_icon().isNull()
    assert save_ico(str(tmp_path / "tico.ico"))


def test_self_test_flag(app, tmp_path, monkeypatch) -> None:
    import sys

    from tico.__main__ import _self_test

    monkeypatch.setenv("TICO_HOME", str(tmp_path))
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr(sys, "argv", ["tico", "--self-test"])
    monkeypatch.setattr(app, "quit", lambda: None)
    w = TicoWindow()
    monkeypatch.setattr(w, "quit", lambda: None)
    assert _self_test(app, w) == 0
    w.memory.close()
    w.close()


def test_menu_changes_and_saves_the_reminders(app, tmp_path, monkeypatch) -> None:
    from tico.config import Config

    monkeypatch.setenv("TICO_HOME", str(tmp_path))
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    w = TicoWindow()
    menu = w.build_menu()
    items = {a.text(): a for a in menu.actions()}
    pause = {a.text(): a for a in items["Lembrar de pausa ☕"].menu().actions()}
    water = {a.text(): a for a in items["Lembrar de água 💧"].menu().actions()}
    assert pause["A cada 50 minutos"].isChecked()
    assert water["A cada 60 minutos"].isChecked()

    pause["A cada 1 minuto (para testar)"].trigger()
    water["Desligado"].trigger()
    items["Não perturbe 🤫"].trigger()
    companion = w.brain.companion
    assert (companion.break_minutes, companion.water_minutes) == (1, 0)
    assert companion.do_not_disturb
    assert "Não perturbe" in w.mood_text()
    saved = Config.load()
    assert (saved.break_minutes, saved.water_minutes, saved.do_not_disturb) == (1, 0, True)
    w.memory.close()
    w.close()

    w2 = TicoWindow()  # continua valendo quando ele abre de novo
    assert w2.brain.companion.break_minutes == 1
    assert w2.brain.quiet
    w2.memory.close()
    w2.close()


def test_reminders_never_call_the_ai(app, tmp_path, monkeypatch) -> None:
    from tico import window
    from tico.companion import Presence

    monkeypatch.setenv("TICO_HOME", str(tmp_path))
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    w = TicoWindow()
    w.set_break_minutes(1)
    monkeypatch.setattr(w.chat, "reply", lambda *a: pytest.fail("chamou a IA"))
    clock = [0.0]
    monkeypatch.setattr(window.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(window, "read_presence", Presence)
    for _ in range(61):
        w._observe()
        clock[0] += 1
    assert w.brain.speech
    assert w.usage.total_messages == 0
    w.memory.close()
    w.close()
