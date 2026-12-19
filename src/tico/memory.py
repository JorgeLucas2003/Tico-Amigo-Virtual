"""Memória do Tico: o que ele lembra entre uma abertura e outra.

Tudo fica num arquivo SQLite no computador do usuário
(``~/.tico/memoria.sqlite3``). Nada é enviado para fora, a não ser os fatos
lembrados, que vão junto do prompt da IA para o Tico saber quem você é.

O que é guardado:
- **fatos**: frases curtas que a IA marcou como importantes ("O humano se
  chama Lucas", "Gosta de pizza"). Só os mais recentes vão para o prompt,
  para não gastar tokens.
- **conversas**: o registro do que foi dito, só para o usuário ver.
- **estado**: o humor do Tico e a última vez que ele foi aberto.

O usuário pode ver, apagar ou desligar tudo pela janela "Memória do Tico".
"""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .brain import Brain
from .config import config_dir

MAX_FACTS = 50  # guardados no total
PROMPT_FACTS = 15  # enviados no prompt (os mais recentes)
MAX_FACT_CHARS = 120
MAX_LOG_LINES = 500

SCHEMA = """
CREATE TABLE IF NOT EXISTS facts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    text TEXT NOT NULL UNIQUE,
    created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts REAL NOT NULL,
    who TEXT NOT NULL,
    text TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS state (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""


def memory_path() -> Path:
    return config_dir() / "memoria.sqlite3"


@dataclass
class Fact:
    id: int
    text: str
    created_at: float


class Memory:
    """Acesso à memória. Pode ser usado da thread da IA e da janela."""

    def __init__(self, path: Path | str | None = None) -> None:
        self.path = Path(path) if path else memory_path()
        if str(self.path) != ":memory:":
            self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._db = sqlite3.connect(str(self.path), check_same_thread=False)
        self._db.executescript(SCHEMA)
        self._db.commit()

    def close(self) -> None:
        with self._lock:
            self._db.close()

    # ---------------------------------------------------------------- fatos
    def add_fact(self, text: str) -> bool:
        """Guarda um fato. Devolve False se estava vazio ou repetido."""
        text = " ".join(text.split())[:MAX_FACT_CHARS].strip()
        if not text:
            return False
        with self._lock:
            known = {row[0].casefold() for row in self._db.execute("SELECT text FROM facts")}
            if text.casefold() in known:
                return False
            self._db.execute(
                "INSERT INTO facts (text, created_at) VALUES (?, ?)", (text, time.time())
            )
            # Esquece os mais antigos quando passa do limite.
            self._db.execute(
                "DELETE FROM facts WHERE id NOT IN (SELECT id FROM facts ORDER BY id DESC LIMIT ?)",
                (MAX_FACTS,),
            )
            self._db.commit()
        return True

    def facts(self, limit: int | None = None) -> list[Fact]:
        """Fatos do mais antigo para o mais novo (``limit`` = só os N mais novos)."""
        with self._lock:
            rows = self._db.execute(
                "SELECT id, text, created_at FROM facts ORDER BY id DESC LIMIT ?",
                (limit if limit is not None else -1,),
            ).fetchall()
        return [Fact(*row) for row in reversed(rows)]

    def delete_fact(self, fact_id: int) -> None:
        with self._lock:
            self._db.execute("DELETE FROM facts WHERE id = ?", (fact_id,))
            self._db.commit()

    def prompt_text(self) -> str:
        """Trecho do prompt com o que o Tico lembra (vazio se não lembra nada)."""
        facts = self.facts(PROMPT_FACTS)
        if not facts:
            return ""
        lines = "\n".join(f"- {f.text}" for f in facts)
        return f"\nO que você lembra do seu humano (de conversas anteriores):\n{lines}\n"

    # ------------------------------------------------------------ conversas
    def log(self, who: str, text: str) -> None:
        with self._lock:
            self._db.execute(
                "INSERT INTO log (ts, who, text) VALUES (?, ?, ?)", (time.time(), who, text)
            )
            self._db.execute(
                "DELETE FROM log WHERE id NOT IN (SELECT id FROM log ORDER BY id DESC LIMIT ?)",
                (MAX_LOG_LINES,),
            )
            self._db.commit()

    def recent_log(self, limit: int = 100) -> list[tuple[float, str, str]]:
        with self._lock:
            rows = self._db.execute(
                "SELECT ts, who, text FROM log ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return list(reversed(rows))

    # --------------------------------------------------------------- estado
    def get_state(self, key: str, default: Any = None) -> Any:
        with self._lock:
            row = self._db.execute("SELECT value FROM state WHERE key = ?", (key,)).fetchone()
        if row is None:
            return default
        try:
            return json.loads(row[0])
        except json.JSONDecodeError:
            return default

    def set_state(self, key: str, value: Any) -> None:
        with self._lock:
            self._db.execute(
                "INSERT INTO state (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, json.dumps(value)),
            )
            self._db.commit()

    # ---------------------------------------------------------- apagar tudo
    def clear(self) -> None:
        with self._lock:
            self._db.executescript("DELETE FROM facts; DELETE FROM log; DELETE FROM state;")
            self._db.commit()


# ------------------------------------------------------------ humor salvo
def save_mood(memory: Memory, brain: Brain, now: float | None = None) -> None:
    m = brain.mood
    memory.set_state(
        "mood",
        {
            "energy": m.energy,
            "happiness": m.happiness,
            "annoyance": m.annoyance,
            "hunger": m.hunger,
            "saved_at": now if now is not None else time.time(),
        },
    )


def restore_mood(memory: Memory, brain: Brain, now: float | None = None) -> float | None:
    """Recupera o humor salvo, considerando o tempo que o Tico ficou fechado.

    Enquanto fechado ele "dormiu" (recupera energia), ficou com fome e a
    irritação passou. Devolve quantos segundos ele ficou fechado (ou None se
    é a primeira vez).
    """
    data = memory.get_state("mood")
    if not isinstance(data, dict):
        return None
    now = now if now is not None else time.time()
    away = max(0.0, now - float(data.get("saved_at", now)))
    hours = away / 3600
    m = brain.mood
    m.energy = float(data.get("energy", m.energy)) + 0.25 * hours
    m.hunger = float(data.get("hunger", m.hunger)) + 0.08 * hours
    m.happiness = float(data.get("happiness", m.happiness))
    m.annoyance = float(data.get("annoyance", m.annoyance)) - 0.5 * hours
    m.clamp()
    return away


def welcome_text(away_seconds: float | None, greeting: str, name: str = "") -> str:
    """Saudação ao abrir, com "saudade" se ficou muito tempo fechado."""
    who = f", {name}" if name else ""
    if away_seconds is None:
        return greeting
    days = away_seconds / 86400
    if days >= 7:
        return f"Você sumiu{who}! Faz {int(days)} dias... senti saudade!"
    if days >= 1:
        n = int(days)
        return f"Oi de novo{who}! Faz {n} dia{'s' if n > 1 else ''} que a gente não se vê!"
    if away_seconds >= 3 * 3600:
        hello = greeting.split("!")[0] + "!" if "!" in greeting else greeting
        return f"Voltou{who}! {hello}"
    return f"Oi de novo{who}!"
