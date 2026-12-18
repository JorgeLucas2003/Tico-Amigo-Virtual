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


def test_window_ticks(app) -> None:
    w = TicoWindow()
    w.show()
    for _ in range(10):
        w._tick()
    w.brain.on_click()
    w._tick()
    w.close()
