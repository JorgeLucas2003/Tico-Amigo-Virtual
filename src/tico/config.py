"""Configurações locais do Tico (ficam só no computador do usuário).

O arquivo fica em ``~/.tico/config.json``. Hoje ele guarda a chave de API
e o modelo de IA usado na conversa. Nada aqui é enviado para lugar nenhum.
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path

DEFAULT_MODEL = "claude-opus-5-5"


def config_dir() -> Path:
    return Path(os.environ.get("TICO_HOME", Path.home() / ".tico"))


def config_path() -> Path:
    return config_dir() / "config.json"


@dataclass
class Config:
    api_key: str = ""
    model: str = DEFAULT_MODEL
    user_name: str = ""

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
        return cls(**known)

    def save(self) -> None:
        path = config_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(self), indent=2, ensure_ascii=False), encoding="utf-8")
        try:
            path.chmod(0o600)  # só o próprio usuário lê (Linux/Mac)
        except OSError:
            pass
