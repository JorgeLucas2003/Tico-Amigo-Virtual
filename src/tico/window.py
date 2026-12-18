"""Janela transparente onde o Tico vive."""

from __future__ import annotations

import time

from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtGui import QAction, QCursor, QGuiApplication, QPainter
from PySide6.QtWidgets import QMenu, QWidget

from .brain import Brain, State
from .sprite import BUBBLE_H, SPRITE_H, SPRITE_W, draw_bubble, draw_tico

FPS = 30
# Distância (px) do cursor que deixa o Tico curioso.
CURIOUS_RADIUS = 120
# Quanto o mouse precisa se mover para um clique virar "arrastar".
DRAG_THRESHOLD = 5


class TicoWindow(QWidget):
    def __init__(self, brain: Brain | None = None) -> None:
        super().__init__()
        self.setWindowTitle("Tico")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool  # não aparece na barra de tarefas
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedSize(SPRITE_W + 40, SPRITE_H + BUBBLE_H)

        min_x, max_x, floor_y = self._screen_bounds()
        self.brain = brain or Brain(min_x=min_x, max_x=max_x, floor_y=floor_y)

        self._press_pos: QPoint | None = None
        self._grab_offset = QPoint()
        self._dragging = False
        self._cursor_was_near = False
        self._start = time.monotonic()
        self._last = self._start

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(1000 // FPS)

        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            screen.availableGeometryChanged.connect(self._on_screen_changed)

        self._sync_position()

    # ---------------------------------------------------------- loop
    def _tick(self) -> None:
        now = time.monotonic()
        dt = min(now - self._last, 0.1)  # evita saltos se o PC travar
        self._last = now

        self._check_cursor()
        self.brain.update(dt)
        self.setToolTip(self.mood_text())
        self._sync_position()
        self.update()

    def mood_text(self) -> str:
        m = self.brain.mood
        return (
            f"Tico está {self.brain.state.value}\n"
            f"Energia: {m.energy:.0%}  Fome: {m.hunger:.0%}\n"
            f"Felicidade: {m.happiness:.0%}  Irritação: {m.annoyance:.0%}"
        )

    def _check_cursor(self) -> None:
        center = self.geometry().center()
        distance = (QCursor.pos() - center).manhattanLength()
        near = distance < CURIOUS_RADIUS
        if near and not self._cursor_was_near:
            self.brain.on_cursor_near()
        self._cursor_was_near = near

    def _sync_position(self) -> None:
        self.move(int(self.brain.x), int(self.brain.y))

    def _screen_bounds(self) -> tuple[float, float, float]:
        screen = QGuiApplication.primaryScreen()
        geo = screen.availableGeometry()
        return (
            float(geo.left()),
            float(geo.right() - self.width()),
            float(geo.bottom() - self.height()),
        )

    def _on_screen_changed(self) -> None:
        self.brain.set_bounds(*self._screen_bounds())

    # ---------------------------------------------------------- desenho
    def paintEvent(self, event) -> None:  # noqa: N802 (nome do Qt)
        p = QPainter(self)
        t = time.monotonic() - self._start
        p.translate(20, 0)
        draw_tico(p, self.brain.state, self.brain.direction, t)
        p.resetTransform()
        if self.brain.speech:
            draw_bubble(p, self.brain.speech, self.width())
        p.end()

    # ---------------------------------------------------------- mouse
    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._press_pos = event.globalPosition().toPoint()
            self._grab_offset = self._press_pos - self.pos()
            self._dragging = False

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._press_pos is None:
            return
        pos = event.globalPosition().toPoint()
        if not self._dragging and (pos - self._press_pos).manhattanLength() > DRAG_THRESHOLD:
            self._dragging = True
            self.brain.on_drag_start()
        if self._dragging:
            target = pos - self._grab_offset
            self.brain.on_drag_move(target.x(), target.y())
            self._sync_position()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() != Qt.MouseButton.LeftButton:
            return
        if self._dragging:
            self.brain.on_drag_end()
        else:
            self.brain.on_click()
        self._press_pos = None
        self._dragging = False

    def contextMenuEvent(self, event) -> None:  # noqa: N802
        menu = QMenu(self)
        sleep = QAction("Dormir", menu)
        sleep.triggered.connect(self.brain.sleep)
        wake = QAction("Acordar", menu)
        wake.triggered.connect(self.brain.wake_up)
        feed = QAction("Dar queijo 🧀", menu)
        feed.triggered.connect(self.brain.feed)
        quit_ = QAction("Sair", menu)
        quit_.triggered.connect(self.close)
        menu.addAction(feed)
        menu.addAction(wake if self.brain.state is State.SLEEP else sleep)
        menu.addSeparator()
        menu.addAction(quit_)
        menu.exec(event.globalPos())
