"""Caixinha de conversa que aparece em cima do Tico."""

from __future__ import annotations

import html

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QLineEdit,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

PANEL_W = 280
PANEL_H = 220

STYLE = """
QFrame#panel {
    background: #ffffff;
    border: 1.5px solid #555555;
    border-radius: 12px;
}
QTextBrowser {
    border: none;
    background: transparent;
    font-size: 10pt;
}
QLineEdit {
    border: 1px solid #bbbbbb;
    border-radius: 8px;
    padding: 4px 8px;
    font-size: 10pt;
}
QPushButton#close {
    border: none;
    color: #777777;
    font-weight: bold;
}
"""


class ChatWindow(QWidget):
    """Histórico + campo de texto. Emite ``message_sent`` com o texto digitado."""

    message_sent = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Conversar com o Tico")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedSize(PANEL_W, PANEL_H)
        self.setStyleSheet(STYLE)

        panel = QFrame(self)
        panel.setObjectName("panel")
        panel.setGeometry(0, 0, PANEL_W, PANEL_H)

        close = QPushButton("✕", panel)
        close.setObjectName("close")
        close.setFixedSize(20, 20)
        close.move(PANEL_W - 26, 4)
        close.clicked.connect(self.hide)

        self.history = QTextBrowser(panel)
        self.history.setOpenExternalLinks(False)
        self.input = QLineEdit(panel)
        self.input.setPlaceholderText("Fale com o Tico e aperte Enter...")
        self.input.setMaxLength(500)
        self.input.returnPressed.connect(self._send)

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(10, 22, 10, 10)
        layout.addWidget(self.history)
        layout.addWidget(self.input)

    # ------------------------------------------------------------------ API
    def add_user(self, text: str) -> None:
        self._append(f"<p align='right'><b>Você:</b> {html.escape(text)}</p>")

    def add_tico(self, text: str) -> None:
        self._append(f"<p><b>🐭 Tico:</b> {html.escape(text)}</p>")

    def set_waiting(self, waiting: bool) -> None:
        self.input.setEnabled(not waiting)
        self.input.setPlaceholderText(
            "O Tico está pensando..." if waiting else "Fale com o Tico e aperte Enter..."
        )
        if not waiting:
            self.input.setFocus()

    def place_above(self, tico_top_left: QPoint, tico_width: int) -> None:
        """Posiciona a caixinha logo acima do Tico, sem sair da tela."""
        x = tico_top_left.x() + tico_width // 2 - PANEL_W // 2
        y = tico_top_left.y() - PANEL_H + 10
        screen = self.screen().availableGeometry() if self.screen() else None
        if screen is not None:
            x = max(screen.left(), min(x, screen.right() - PANEL_W))
            y = max(screen.top(), y)
        self.move(x, y)

    def open(self) -> None:
        self.show()
        self.raise_()
        self.activateWindow()
        self.input.setFocus()

    # ------------------------------------------------------------- interno
    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() == Qt.Key.Key_Escape:
            self.hide()
        else:
            super().keyPressEvent(event)

    def _send(self) -> None:
        text = self.input.text().strip()
        if not text:
            return
        self.input.clear()
        self.add_user(text)
        self.message_sent.emit(text)

    def _append(self, fragment: str) -> None:
        self.history.append(fragment)
        bar = self.history.verticalScrollBar()
        bar.setValue(bar.maximum())
