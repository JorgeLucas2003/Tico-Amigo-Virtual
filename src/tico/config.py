"""Configurações locais do Tico (ficam só no computador do usuário).

O arquivo fica em ``~/.tico/config.json``. Hoje ele guarda a chave de API,
o modelo de IA usado na conversa, o limite de gasto diário e os
lembretes. Nada aqui é enviado para lugar nenhum.
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path

# Haiku é o modelo mais barato da Anthropic: o Tico precisa gastar pouco.
DEFAULT_MODEL = "claude-haiku-5-5"
# Modelo padrão das versões antigas (até a v0.3); quem tinha ele salvo passa
# a usar o padrão novo automaticamente.
LEGACY_DEFAULT_MODEL = "claude-opus-5-5"
# Limite de gasto por dia, em dólares (0 = sem limite).
DEFAULT_DAILY_LIMIT_USD = 0.50


def config_dir() -> Path:
    return Path(os.environ.get("TICO_HOME", Path.home() / ".tico"))


def config_path() -> Path:
    return config_dir() / "config.json"


@dataclass
class Config:
    provider: str = "anthropic"  # veja tico.providers.PRESETS
    base_url: str = ""  # só para provedores compatíveis com OpenAI
    api_key: str = ""
    model: str = DEFAULT_MODEL
    user_name: str = ""
    daily_limit_usd: float = DEFAULT_DAILY_LIMIT_USD
    memory_enabled: bool = True  # o Tico lembra das conversas
    break_minutes: int = 50  # lembrete de pausa (0 = desligado)
    water_minutes: int = 60  # lembrete de água (0 = desligado)
    do_not_disturb: bool = False

    @classmethod
    def load(cls) -> Config:
        path = config_path()
        if not path.exists():
            return cls()
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return cls()
        known = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        legacy = known.get("model") == LEGACY_DEFAULT_MODEL
        if legacy and known.get("provider", "anthropic") == "anthropic":
            known["model"] = DEFAULT_MODEL
        try:
            return cls(**known)
        except TypeError:
            return cls()

    def save(self) -> None:
        path = config_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(self), indent=2, ensure_ascii=False), encoding="utf-8")
        try:
            path.chmod(0o600)  # só o próprio usuário lê (Linux/Mac)
        except OSError:
            pass
