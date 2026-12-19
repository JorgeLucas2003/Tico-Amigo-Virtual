"""Janela "Configurar IA": escolher provedor, modelo, chave e limite."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QVBoxLayout,
)

from .config import Config
from .providers import PRESETS, preset


class SettingsDialog(QDialog):
    def __init__(self, config: Config, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Configurar a IA do Tico")
        self.setMinimumWidth(440)
        self._config = config
        self._last_hint = preset(config.provider).model_hint

        self.provider = QComboBox()
        for key, p in PRESETS.items():
            self.provider.addItem(p.name, key)
        index = self.provider.findData(config.provider)
        self.provider.setCurrentIndex(max(index, 0))

        self.base_url = QLineEdit(config.base_url)
        self.model = QLineEdit(config.model)
        self.api_key = QLineEdit(config.api_key)
        self.api_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.user_name = QLineEdit(config.user_name)
        self.user_name.setPlaceholderText("Como o Tico deve te chamar?")
        self.limit = QDoubleSpinBox()
        self.limit.setRange(0, 100)
        self.limit.setDecimals(2)
        self.limit.setSingleStep(0.10)
        self.limit.setPrefix("US$ ")
        self.limit.setSpecialValueText("sem limite")
        self.limit.setValue(config.daily_limit_usd)

        self.help = QLabel()
        self.help.setWordWrap(True)
        self.help.setOpenExternalLinks(True)

        form = QFormLayout()
        form.addRow("IA:", self.provider)
        form.addRow("Endereço da API:", self.base_url)
        form.addRow("Modelo:", self.model)
        form.addRow("Chave de API:", self.api_key)
        form.addRow("Seu nome:", self.user_name)
        form.addRow("Limite de gasto/dia:", self.limit)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Save).setText("Salvar")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(self.help)
        layout.addWidget(buttons)

        self.provider.currentIndexChanged.connect(self._on_provider_changed)
        self._refresh(first=True)

    # ------------------------------------------------------------------ API
    def apply_to(self, config: Config) -> None:
        """Copia o que foi preenchido para a configuração."""
        p = preset(self.selected_provider())
        config.provider = self.selected_provider()
        config.base_url = "" if p.kind == "anthropic" else self.base_url.text().strip()
        config.model = self.model.text().strip() or p.model_hint
        config.api_key = self.api_key.text().strip()
        config.user_name = self.user_name.text().strip()
        config.daily_limit_usd = round(self.limit.value(), 2)

    def selected_provider(self) -> str:
        return self.provider.currentData()

    # ------------------------------------------------------------- interno
    def _on_provider_changed(self) -> None:
        self._refresh(first=False)

    def _refresh(self, first: bool) -> None:
        p = preset(self.selected_provider())
        is_openai = p.kind == "openai"

        self.base_url.setEnabled(is_openai)
        if is_openai and (not first or not self.base_url.text()):
            self.base_url.setText(p.base_url)
        if not is_openai:
            self.base_url.clear()

        # Troca o modelo de exemplo quando o usuário não digitou outro.
        current = self.model.text().strip()
        if not first and (not current or current == self._last_hint):
            self.model.setText(p.model_hint)
        self._last_hint = p.model_hint
        self.model.setPlaceholderText(p.model_hint or "nome do modelo (veja no site do provedor)")

        self.api_key.setEnabled(p.needs_key or p.kind == "openai")
        self.api_key.setPlaceholderText("não precisa" if p.local else "cole aqui sua chave")

        lines = []
        if p.local:
            lines.append(
                "🔒 Roda no seu computador: grátis e nada sai da sua máquina. "
                "Instale o programa, baixe um modelo e deixe ele aberto."
            )
        elif p.kind == "anthropic":
            lines.append(
                "Sem chave, o Tico também usa a variável ANTHROPIC_API_KEY ou o login "
                "do comando <code>ant auth login</code>."
            )
        else:
            lines.append(
                "O Tico não conhece o preço desse provedor: ele conta os tokens, "
                "mas o limite em dólar só vale para a Anthropic."
            )
        if p.key_url:
            label = "Baixar" if p.local else "Onde pego a chave?"
            lines.append(f"<a href='{p.key_url}'>{label}</a>")
        lines.append("A chave fica salva só neste computador, em ~/.tico/config.json.")
        self.help.setText("<br>".join(lines))
