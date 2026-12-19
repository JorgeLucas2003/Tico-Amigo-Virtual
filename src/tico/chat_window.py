"""Caixinha de conversa que aparece em cima do Tico."""

from __future__ import annotations

import html

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import (
    QFrame,
    QLabel,
    QLineEdit,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

PANEL_W = 280
PANEL_H = 250

# Cores fixas (não dependem do tema claro/escuro do sistema).
TEXT = "#ffffff"
USER_NAME = "#9ad0ff"
TICO_NAME = "#ffd54a"

STYLE = """
QFrame#panel {
    background: rgba(25, 25, 35, 215);
    border: 1.5px solid rgba(255, 255, 255, 90);
    border-radius: 12px;
}
QTextBrowser {
    border: none;
    background: transparent;
    color: #ffffff;
    font-size: 10pt;
}
QLineEdit {
    background: rgba(255, 255, 255, 30);
    color: #ffffff;
    border: 1px solid rgba(255, 255, 255, 80);
    border-radius: 8px;
    padding: 4px 8px;
    font-size: 10pt;
}
QLabel#footer {
    color: rgba(255, 255, 255, 150);
    font-size: 8pt;
}
QPushButton#close {
    border: none;
    background: transparent;
    color: #dddddd;
    font-weight: bold;
}
QScrollBar:vertical {
    background: transparent;
    width: 6px;
}
QScrollBar::handle:vertical {
    background: rgba(255, 255, 255, 90);
    border-radius: 3px;
}
QScrollBar::add-line, QScrollBar::sub-line { height: 0; }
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
        self.history.document().setDefaultStyleSheet(f"p {{ color: {TEXT}; }}")
        self.input = QLineEdit(panel)
        palette = self.input.palette()
        palette.setColor(QPalette.ColorRole.Text, QColor(TEXT))
        palette.setColor(QPalette.ColorRole.PlaceholderText, QColor(255, 255, 255, 140))
        self.input.setPalette(palette)
        self.input.setPlaceholderText("Fale com o Tico e aperte Enter...")
        self.input.setMaxLength(500)
        self.input.returnPressed.connect(self._send)

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(10, 22, 10, 10)
        layout.addWidget(self.history)
        layout.addWidget(self.input)
        self.footer = QLabel(panel)
        self.footer.setObjectName("footer")
        self.footer.setWordWrap(True)
        layout.addWidget(self.footer)

    # ------------------------------------------------------------------ API
    def add_user(self, text: str) -> None:
        self._append(
            f"<p style='color:{TEXT}'><b style='color:{USER_NAME}'>Você:</b> "
            f"{html.escape(text)}</p>"
        )

    def add_tico(self, text: str) -> None:
        self._append(
            f"<p style='color:{TEXT}'><b style='color:{TICO_NAME}'>🐭 Tico:</b> "
            f"{html.escape(text)}</p>"
        )

    def set_footer(self, text: str) -> None:
        self.footer.setText(text)
        self.footer.setVisible(bool(text))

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
        y = tico_top_left.y() - PANEL_H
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
