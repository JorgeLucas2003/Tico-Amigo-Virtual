"""Testes da memória do Tico (SQLite em pasta temporária)."""

import json
import random
from types import SimpleNamespace

import pytest

from tico.brain import Brain
from tico.chat import RESPONSE_SCHEMA, TicoChat, build_chat, parse_reply_text
from tico.config import Config
from tico.memory import (
    MAX_FACT_CHARS,
    MAX_FACTS,
    PROMPT_FACTS,
    Memory,
    restore_mood,
    save_mood,
    welcome_text,
)


@pytest.fixture
def memory(tmp_path) -> Memory:
    m = Memory(tmp_path / "memoria.sqlite3")
    yield m
    m.close()


@pytest.fixture
def brain() -> Brain:
    return Brain(min_x=0, max_x=500, floor_y=300, rng=random.Random(1), hour_fn=lambda: 15)


class FakeClient:
    def __init__(self, data):
        self.calls = []
        self.data = data
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(
            model=kwargs["model"],
            usage=SimpleNamespace(input_tokens=10, output_tokens=5),
            stop_reason="end_turn",
            content=[SimpleNamespace(type="text", text=json.dumps(self.data))],
        )


def test_facts_are_saved_deduplicated_and_trimmed(memory: Memory) -> None:
    assert memory.add_fact("Gosta de pizza")
    assert not memory.add_fact("gosta de PIZZA")  # repetido
    assert not memory.add_fact("   ")
    memory.add_fact("x" * 500)
    texts = [f.text for f in memory.facts()]
    assert texts[0] == "Gosta de pizza"
    assert len(texts[1]) == MAX_FACT_CHARS


def test_oldest_facts_are_forgotten(memory: Memory) -> None:
    for i in range(MAX_FACTS + 5):
        memory.add_fact(f"fato {i}")
    facts = memory.facts()
    assert len(facts) == MAX_FACTS
    assert facts[0].text == "fato 5"
    assert facts[-1].text == f"fato {MAX_FACTS + 4}"


def test_prompt_only_has_recent_facts(memory: Memory) -> None:
    assert memory.prompt_text() == ""
    for i in range(PROMPT_FACTS + 3):
        memory.add_fact(f"fato {i}")
    text = memory.prompt_text()
    assert "fato 0\n" not in text
    assert f"fato {PROMPT_FACTS + 2}" in text
    assert text.count("\n- ") == PROMPT_FACTS


def test_delete_and_clear(memory: Memory) -> None:
    memory.add_fact("A")
    memory.add_fact("B")
    memory.log("voce", "oi")
    memory.set_state("x", 1)
    memory.delete_fact(memory.facts()[0].id)
    assert [f.text for f in memory.facts()] == ["B"]
    memory.clear()
    assert memory.facts() == []
    assert memory.recent_log() == []
    assert memory.get_state("x") is None


def test_memory_survives_reopening(tmp_path) -> None:
    path = tmp_path / "m.sqlite3"
    m = Memory(path)
    m.add_fact("Tem um gato chamado Bolinha")
    m.close()
    m2 = Memory(path)
    assert m2.facts()[0].text == "Tem um gato chamado Bolinha"
    m2.close()


def test_chat_remembers_and_uses_facts(memory: Memory, brain: Brain) -> None:
    client = FakeClient({"fala": "Que legal!", "emocao": "feliz", "lembrar": "Gosta de pizza"})
    chat = TicoChat(client=client, memory=memory)
    chat.reply("Eu amo pizza", brain)
    assert [f.text for f in memory.facts()] == ["Gosta de pizza"]
    assert [who for _, who, _ in memory.recent_log()] == ["voce", "tico"]
    # Na próxima mensagem, o fato vai no prompt.
    chat.reply("Lembra do que eu gosto?", brain)
    assert "Gosta de pizza" in client.calls[1]["system"]
    assert "lembrar" in RESPONSE_SCHEMA["required"]


def test_empty_lembrar_saves_nothing(memory: Memory, brain: Brain) -> None:
    chat = TicoChat(
        client=FakeClient({"fala": "Oi", "emocao": "neutro", "lembrar": ""}), memory=memory
    )
    chat.reply("oi", brain)
    assert memory.facts() == []


def test_parse_reads_lembrar() -> None:
    reply = parse_reply_text('{"fala": "Oi", "emocao": "feliz", "lembrar": "Mora em SP"}')
    assert reply.remember == "Mora em SP"
    assert parse_reply_text('{"fala": "Oi", "emocao": "feliz"}').remember == ""


def test_build_chat_passes_memory(memory: Memory, tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("TICO_HOME", str(tmp_path))
    assert build_chat(Config(provider="ollama"), memory=memory).memory is memory


def test_mood_persists_and_time_passes(memory: Memory, brain: Brain) -> None:
    assert restore_mood(memory, brain) is None  # primeira vez
    brain.mood.energy = 0.2
    brain.mood.hunger = 0.1
    brain.mood.annoyance = 0.9
    save_mood(memory, brain, now=1000.0)

    other = Brain(min_x=0, max_x=500, floor_y=300)
    away = restore_mood(memory, other, now=1000.0 + 2 * 3600)  # 2 horas depois
    assert away == pytest.approx(7200)
    assert other.mood.energy == pytest.approx(0.7)  # descansou
    assert other.mood.hunger == pytest.approx(0.26)  # ficou com fome
    assert other.mood.annoyance == pytest.approx(0.0)  # a irritação passou


@pytest.mark.parametrize(
    ("away", "expected"),
    [
        (None, "Boa tarde! Eu sou o Tico!"),
        (60, "Oi de novo, Lucas!"),
        (5 * 3600, "Voltou, Lucas! Boa tarde!"),
        (86400 * 2, "Faz 2 dias"),
        (86400 * 10, "senti saudade"),
    ],
)
def test_welcome_text(away, expected) -> None:
    assert expected in welcome_text(away, "Boa tarde! Eu sou o Tico!", "Lucas")
