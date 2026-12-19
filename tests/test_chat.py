"""Testes da conversa, com um cliente falso (nada é enviado para a internet)."""

import json
import random
from types import SimpleNamespace

import pytest

from tico.brain import Brain, State
from tico.chat import (
    MAX_TURNS,
    REFUSAL_REPLY,
    RESPONSE_SCHEMA,
    TicoChat,
    make_client,
    mood_note,
)
from tico.config import Config
from tico.usage import UsageTracker, cost_of


class FakeClient:
    """Imita ``anthropic.Anthropic`` o suficiente para os testes."""

    def __init__(self, replies=None, stop_reason="end_turn", error=None, usage=None, model=None):
        self.usage = usage or SimpleNamespace(input_tokens=1000, output_tokens=100)
        self.model = model
        self.calls = []
        self.replies = list(replies or [{"fala": "Oi! Squeak!", "emocao": "feliz"}])
        self.stop_reason = stop_reason
        self.error = error
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        if self.error:
            raise self.error
        data = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        text = data if isinstance(data, str) else json.dumps(data)
        return SimpleNamespace(
            model=self.model or kwargs["model"],
            usage=self.usage,
            stop_reason=self.stop_reason,
            content=[SimpleNamespace(type="text", text=text)],
        )


@pytest.fixture
def brain() -> Brain:
    return Brain(min_x=0, max_x=500, floor_y=300, rng=random.Random(1), hour_fn=lambda: 9)


def test_offline_without_client(brain: Brain) -> None:
    chat = TicoChat(client=None)
    reply = chat.reply("oi", brain)
    assert reply.offline
    assert reply.text
    assert chat.messages == []


def test_reply_parses_speech_and_emotion(brain: Brain) -> None:
    chat = TicoChat(client=FakeClient())
    reply = chat.reply("Oi Tico!", brain)
    assert reply.text == "Oi! Squeak!"
    assert reply.emotion == "feliz"
    assert reply.state is State.HAPPY
    assert not reply.offline


def test_request_shape(brain: Brain) -> None:
    client = FakeClient()
    TicoChat(client=client, model="claude-opus-5-5", user_name="Lucas").reply("oi", brain)
    call = client.calls[0]
    assert call["model"] == "claude-opus-5-5"
    assert call["fallbacks"] == "default"
    assert "server-side-fallback-2026-07-01" in call["betas"]
    assert call["output_config"]["format"]["schema"] == RESPONSE_SCHEMA
    assert "Lucas" in call["system"]
    # Mensagem do usuário seguida do humor como mensagem de sistema.
    assert call["messages"][-2] == {"role": "user", "content": "oi"}
    assert call["messages"][-1]["role"] == "system"
    assert "manhã" in call["messages"][-1]["content"]


def test_history_grows_without_editing_old_messages(brain: Brain) -> None:
    client = FakeClient()
    chat = TicoChat(client=client)
    chat.reply("um", brain)
    first = list(chat.messages)
    chat.reply("dois", brain)
    assert chat.messages[: len(first)] == first
    assert len(chat.messages) == 6
    assert chat.messages[2]["role"] == "assistant"


def test_refusal_is_not_saved(brain: Brain) -> None:
    chat = TicoChat(client=FakeClient(stop_reason="refusal"))
    reply = chat.reply("algo", brain)
    assert reply.text == REFUSAL_REPLY
    assert chat.messages == []


def test_api_error_becomes_tico_speech(brain: Brain) -> None:
    chat = TicoChat(client=FakeClient(error=RuntimeError("caiu")))
    reply = chat.reply("oi", brain)
    assert reply.text
    assert chat.messages == []


def test_invalid_json_and_unknown_emotion(brain: Brain) -> None:
    chat = TicoChat(client=FakeClient(replies=["texto solto"]))
    assert chat.reply("oi", brain).text == "texto solto"
    chat = TicoChat(client=FakeClient(replies=[{"fala": "x", "emocao": "furioso"}]))
    assert chat.reply("oi", brain).emotion == "neutro"


def test_starts_new_conversation_after_many_turns(brain: Brain) -> None:
    chat = TicoChat(client=FakeClient())
    for i in range(MAX_TURNS):
        chat.reply(f"msg {i}", brain)
    assert chat.turns == MAX_TURNS
    chat.reply("mais uma", brain)
    assert chat.turns == 1
    assert len(chat.messages) == 3


def test_empty_message(brain: Brain) -> None:
    client = FakeClient()
    TicoChat(client=client).reply("   ", brain)
    assert client.calls == []


def test_mood_note_mentions_hunger(brain: Brain) -> None:
    brain.mood.hunger = 0.9
    assert "fome 90%" in mood_note(brain)


def test_express_changes_state(brain: Brain) -> None:
    brain.express(State.JUMP, speech="Wee")
    assert brain.state is State.JUMP
    assert brain.speech == "Wee"


def test_stay_still_while_chatting(brain: Brain) -> None:
    brain.stay_still = True
    brain._enter(State.WALK)
    x = brain.x
    brain.update(1.0)
    assert brain.x == x


def test_make_client_without_credentials(monkeypatch) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)
    monkeypatch.delenv("ANTHROPIC_PROFILE", raising=False)
    monkeypatch.setenv("XDG_CONFIG_HOME", "/caminho/que/nao/existe")
    assert make_client("") is None
    assert make_client("chave-de-teste") is not None


def test_config_roundtrip(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("TICO_HOME", str(tmp_path))
    assert Config.load().api_key == ""
    Config(api_key="abc", user_name="Lucas").save()
    loaded = Config.load()
    assert loaded.api_key == "abc"
    assert loaded.user_name == "Lucas"
    assert loaded.model == "claude-haiku-5-5"


def test_config_ignores_broken_file(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("TICO_HOME", str(tmp_path))
    (tmp_path / "config.json").write_text("{quebrado")
    assert Config.load() == Config()


# ---------------------------------------------------------- gasto


def test_default_model_is_cheap_haiku_without_fallback(brain: Brain) -> None:
    client = FakeClient()
    TicoChat(client=client).reply("oi", brain)
    call = client.calls[0]
    assert call["model"] == "claude-haiku-5-5"
    assert "fallbacks" not in call  # o Haiku 5.5 não tem fallback no servidor
    assert call["output_config"]["effort"] == "low"


def test_cost_calculation() -> None:
    usage = SimpleNamespace(input_tokens=1_000_000, output_tokens=1_000_000)
    assert cost_of("claude-haiku-5-5", usage) == pytest.approx(0.60)
    assert cost_of("claude-opus-5-5", usage) == pytest.approx(24.0)
    cached = SimpleNamespace(input_tokens=0, output_tokens=0, cache_read_input_tokens=1_000_000)
    assert cost_of("claude-haiku-5-5", cached) == pytest.approx(0.01)
    # Modelo desconhecido usa o preço mais alto (não subestima).
    assert cost_of("modelo-novo", usage) > cost_of("claude-opus-5-5", usage)


def test_usage_is_tracked_and_saved(brain: Brain, tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("TICO_HOME", str(tmp_path))
    tracker = UsageTracker.load()
    chat = TicoChat(client=FakeClient(), usage=tracker)
    reply = chat.reply("oi", brain)
    assert reply.cost_usd == pytest.approx((1000 * 0.10 + 100 * 0.50) / 1_000_000)
    assert tracker.today_messages == 1
    loaded = UsageTracker.load()
    assert loaded.total_messages == 1
    assert loaded.total_usd == pytest.approx(reply.cost_usd)
    assert "hoje" in chat.usage_summary()


def test_cost_uses_model_that_answered(brain: Brain, tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("TICO_HOME", str(tmp_path))
    tracker = UsageTracker()
    chat = TicoChat(
        client=FakeClient(model="claude-opus-4-8"), model="claude-opus-5-5", usage=tracker
    )
    reply = chat.reply("oi", brain)
    assert reply.cost_usd == pytest.approx(cost_of("claude-opus-4-8", FakeClient().usage))


def test_daily_limit_stops_calls(brain: Brain, tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("TICO_HOME", str(tmp_path))
    client = FakeClient()
    tracker = UsageTracker(today_usd=0.60)
    chat = TicoChat(client=client, usage=tracker, daily_limit_usd=0.50)
    reply = chat.reply("oi", brain)
    assert client.calls == []
    assert "Limite" in reply.text


def test_no_limit_when_zero(brain: Brain, tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("TICO_HOME", str(tmp_path))
    client = FakeClient()
    chat = TicoChat(client=client, usage=UsageTracker(today_usd=99.0), daily_limit_usd=0)
    chat.reply("oi", brain)
    assert len(client.calls) == 1


def test_new_day_resets_today(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("TICO_HOME", str(tmp_path))
    tracker = UsageTracker(day="2000-01-01", today_usd=1.0, today_messages=5, total_usd=3.0)
    assert not tracker.over_limit(0.5)
    assert tracker.today_usd == 0.0
    assert tracker.total_usd == 3.0


def test_old_default_model_migrates_to_haiku(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("TICO_HOME", str(tmp_path))
    (tmp_path / "config.json").write_text(json.dumps({"api_key": "k", "model": "claude-opus-5-5"}))
    cfg = Config.load()
    assert cfg.model == "claude-haiku-5-5"
    assert cfg.api_key == "k"
    assert cfg.daily_limit_usd == 0.50
