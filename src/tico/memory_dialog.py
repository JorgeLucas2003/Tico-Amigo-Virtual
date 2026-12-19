"""Janela "Memória do Tico": ver, apagar e desligar o que ele lembra."""

from __future__ import annotations

import time

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from .memory import Memory, memory_path


class MemoryDialog(QDialog):
    def __init__(self, memory: Memory | None, enabled: bool, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Memória do Tico")
        self.setMinimumSize(460, 400)
        self.memory = memory
        self.cleared = False

        intro = QLabel(
            "Tudo o que o Tico lembra fica só neste computador, em "
            f"<code>{memory_path()}</code>. Os fatos abaixo vão junto das mensagens "
            "para a IA, para ele saber quem você é."
        )
        intro.setWordWrap(True)

        self.enabled = QCheckBox("Deixar o Tico lembrar das conversas")
        self.enabled.setChecked(enabled)

        # Aba de fatos
        self.facts = QListWidget()
        self.facts.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        forget = QPushButton("Esquecer selecionados")
        forget.clicked.connect(self._forget_selected)
        facts_tab = QWidget()
        facts_layout = QVBoxLayout(facts_tab)
        facts_layout.addWidget(self.facts)
        facts_layout.addWidget(forget, alignment=Qt.AlignmentFlag.AlignRight)

        # Aba de conversas
        self.log = QTextBrowser()
        log_tab = QWidget()
        QVBoxLayout(log_tab).addWidget(self.log)

        tabs = QTabWidget()
        tabs.addTab(facts_tab, "O que ele sabe de você")
        tabs.addTab(log_tab, "Conversas")

        clear = QPushButton("Apagar toda a memória")
        clear.clicked.connect(self._clear_all)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.button(QDialogButtonBox.StandardButton.Close).setText("Fechar")
        buttons.rejected.connect(self.accept)
        bottom = QHBoxLayout()
        bottom.addWidget(clear)
        bottom.addStretch()
        bottom.addWidget(buttons)

        layout = QVBoxLayout(self)
        layout.addWidget(intro)
        layout.addWidget(self.enabled)
        layout.addWidget(tabs)
        layout.addLayout(bottom)

        self.refresh()

    def refresh(self) -> None:
        self.facts.clear()
        self.log.clear()
        if self.memory is None:
            self.facts.addItem("(memória desligada)")
            self.facts.setEnabled(False)
            return
        facts = self.memory.facts()
        if not facts:
            item = QListWidgetItem("O Tico ainda não sabe nada de você. Converse com ele!")
            item.setFlags(Qt.ItemFlag.NoItemFlags)
            self.facts.addItem(item)
        for fact in facts:
            item = QListWidgetItem(fact.text)
            item.setData(Qt.ItemDataRole.UserRole, fact.id)
            self.facts.addItem(item)
        lines = []
        for ts, who, text in self.memory.recent_log(200):
            when = time.strftime("%d/%m %H:%M", time.localtime(ts))
            name = "Você" if who == "voce" else "🐭 Tico"
            lines.append(f"<p><small>{when}</small> <b>{name}:</b> {_escape(text)}</p>")
        self.log.setHtml("".join(lines) or "<p>Nenhuma conversa guardada.</p>")

    def _forget_selected(self) -> None:
        if self.memory is None:
            return
        for item in self.facts.selectedItems():
            fact_id = item.data(Qt.ItemDataRole.UserRole)
            if fact_id is not None:
                self.memory.delete_fact(int(fact_id))
        self.refresh()

    def _clear_all(self) -> None:
        if self.memory is None:
            return
        answer = QMessageBox.question(
            self,
            "Apagar toda a memória",
            "O Tico vai esquecer tudo: fatos, conversas e humor. Não dá para desfazer. Apagar?",
        )
        if answer == QMessageBox.StandardButton.Yes:
            self.memory.clear()
            self.cleared = True
            self.refresh()


def _escape(text: str) -> str:
    import html

    return html.escape(text)
