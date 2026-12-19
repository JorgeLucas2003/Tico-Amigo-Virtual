"""Contador de gasto da IA do Tico.

Soma os tokens de cada resposta da API, calcula o custo aproximado em
dólares e guarda os totais em ``~/.tico/usage.json`` (só no computador do
usuário). Também controla o limite diário de gasto.

Os preços são da tabela pública da Anthropic (dólares por milhão de tokens)
e podem mudar: o valor mostrado é uma estimativa. A cobrança real aparece
no painel da Anthropic.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import date
from typing import Any

from .config import config_dir

# (entrada, saída) em US$ por milhão de tokens.
PRICES: dict[str, tuple[float, float]] = {
    "claude-haiku-5-5": (0.10, 0.50),  # prompts de até 100 mil tokens
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-opus-5-5": (4.00, 20.00),
    "claude-opus-5": (5.00, 25.00),
    "claude-opus-4-8": (5.00, 25.00),
    "claude-fable-5-2": (8.00, 40.00),
}
# Modelo desconhecido: conta pelo preço mais alto, para não subestimar.
UNKNOWN_PRICE = max(PRICES.values())


def price_for(model: str) -> tuple[float, float]:
    return PRICES.get(model, UNKNOWN_PRICE)


def cost_of(model: str, usage: Any) -> float:
    """Custo (US$) de uma resposta, a partir do ``response.usage`` da API."""
    price_in, price_out = price_for(model)

    def n(name: str) -> int:
        return int(getattr(usage, name, 0) or 0)

    input_cost = (
        n("input_tokens")
        + n("cache_creation_input_tokens") * 1.25
        + n("cache_read_input_tokens") * 0.1
    ) * price_in
    return (input_cost + n("output_tokens") * price_out) / 1_000_000


def usage_path():
    return config_dir() / "usage.json"


@dataclass
class UsageTracker:
    day: str = field(default_factory=lambda: date.today().isoformat())
    today_usd: float = 0.0
    today_messages: int = 0
    total_usd: float = 0.0
    total_messages: int = 0
    total_input_tokens: int = 0
    total_output_tokens: int = 0

    @classmethod
    def load(cls) -> UsageTracker:
        path = usage_path()
        tracker = cls()
        if path.exists():
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                tracker = cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})
            except (OSError, json.JSONDecodeError, TypeError):
                tracker = cls()
        tracker._roll_day()
        return tracker

    def save(self) -> None:
        path = usage_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")

    def add(self, model: str, usage: Any, priced: bool = True) -> float:
        """Registra uma resposta e devolve o custo dela.

        ``priced=False`` (IAs de fora da Anthropic ou locais): conta só os
        tokens, porque o Tico não conhece o preço desses modelos.
        """
        self._roll_day()
        cost = cost_of(model, usage) if priced else 0.0
        self.today_usd += cost
        self.today_messages += 1
        self.total_usd += cost
        self.total_messages += 1
        self.total_input_tokens += int(getattr(usage, "input_tokens", 0) or 0)
        self.total_output_tokens += int(getattr(usage, "output_tokens", 0) or 0)
        return cost

    def over_limit(self, daily_limit_usd: float) -> bool:
        """Passou do limite de hoje? Limite 0 ou negativo = sem limite."""
        self._roll_day()
        return daily_limit_usd > 0 and self.today_usd >= daily_limit_usd

    def summary(self) -> str:
        self._roll_day()
        text = (
            f"Gasto com IA hoje: {format_usd(self.today_usd)} "
            f"({self.today_messages} msg) · Total: {format_usd(self.total_usd)}"
        )
        tokens = self.total_input_tokens + self.total_output_tokens
        if tokens:
            text += f" · {format_tokens(tokens)} tokens"
        return text

    def _roll_day(self) -> None:
        today = date.today().isoformat()
        if self.day != today:
            self.day = today
            self.today_usd = 0.0
            self.today_messages = 0


def format_tokens(n: int) -> str:
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f} mi"
    if n >= 1_000:
        return f"{n / 1_000:.1f} mil"
    return str(n)


def format_usd(value: float) -> str:
    if value < 0.01:
        return f"US$ {value:.4f}"
    return f"US$ {value:.2f}"
