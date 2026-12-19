"""Testes dos provedores compatíveis com OpenAI (sem internet)."""

import json
import random
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from tico.brain import Brain, State
from tico.chat import REFUSAL_REPLY, TicoChat, build_chat, parse_reply_text
from tico.config import Config
from tico.providers import PRESETS, OpenAICompatClient, ProviderError, preset
from tico.usage import UsageTracker


@pytest.fixture
def brain() -> Brain:
    return Brain(min_x=0, max_x=500, floor_y=300, rng=random.Random(1), hour_fn=lambda: 21)


class FakeCompat:
    """Imita o OpenAICompatClient."""

    def __init__(self, content='{"fala": "Oi!", "emocao": "animado"}', error=None, finish="stop"):
        self.calls = []
        self.content = content
        self.error = error
        self.finish = finish

    def chat(self, model, messages):
        self.calls.append((model, messages))
        if self.error:
            raise self.error
        return {
            "model": model,
            "choices": [{"message": {"content": self.content}, "finish_reason": self.finish}],
            "usage": {"prompt_tokens": 500, "completion_tokens": 40},
        }


def test_openai_compatible_reply(brain: Brain) -> None:
    client = FakeCompat()
    chat = TicoChat(client=client, model="llama3.2", kind="openai", user_name="Lucas")
    reply = chat.reply("oi", brain)
    assert reply.text == "Oi!"
    assert reply.state is State.JUMP
    model, messages = client.calls[0]
    assert model == "llama3.2"
    assert messages[0]["role"] == "system"
    assert "JSON" in messages[0]["content"]
    assert "Lucas" in messages[0]["content"]
    assert messages[-1]["role"] == "user"
    assert messages[-1]["content"].endswith("oi")
    assert "noite" in messages[-1]["content"]  # humor vai junto


def test_openai_history_grows(brain: Brain) -> None:
    client = FakeCompat()
    chat = TicoChat(client=client, model="m", kind="openai")
    chat.reply("um", brain)
    chat.reply("dois", brain)
    _, messages = client.calls[1]
    assert [m["role"] for m in messages] == ["system", "user", "assistant", "user"]


def test_openai_tokens_counted_without_price(brain: Brain, tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("TICO_HOME", str(tmp_path))
    tracker = UsageTracker()
    chat = TicoChat(client=FakeCompat(), model="gpt-x", kind="openai", usage=tracker)
    reply = chat.reply("oi", brain)
    assert reply.cost_usd == 0
    assert tracker.total_input_tokens == 500
    assert tracker.today_messages == 1
    assert "tokens" in tracker.summary()


@pytest.mark.parametrize(
    ("status", "local", "expected"),
    [
        (401, False, "chave"),
        (429, False, "respirar"),
        (404, False, "modelo"),
        (None, True, "aberta"),
        (None, False, "internet"),
    ],
)
def test_openai_errors(brain: Brain, status, local, expected) -> None:
    chat = TicoChat(
        client=FakeCompat(error=ProviderError("x", status)), model="m", kind="openai", local=local
    )
    reply = chat.reply("oi", brain)
    assert expected in reply.text
    assert chat.messages == []


def test_content_filter_is_refusal(brain: Brain) -> None:
    chat = TicoChat(client=FakeCompat(finish="content_filter"), model="m", kind="openai")
    assert chat.reply("oi", brain).text == REFUSAL_REPLY


@pytest.mark.parametrize(
    ("text", "fala", "emocao"),
    [
        ('{"fala": "Oi", "emocao": "feliz"}', "Oi", "feliz"),
        ('```json\n{"fala": "Oi", "emocao": "curioso"}\n```', "Oi", "curioso"),
        ('Claro! {"fala": "Squeak", "emocao": "irritado"} pronto', "Squeak", "irritado"),
        ("Só texto, sem JSON.", "Só texto, sem JSON.", "neutro"),
        ('{"fala": "x", "emocao": "bravo"}', "x", "neutro"),
    ],
)
def test_tolerant_parsing(text, fala, emocao) -> None:
    reply = parse_reply_text(text)
    assert reply.text == fala
    assert reply.emotion == emocao


def test_build_chat_for_each_preset(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("TICO_HOME", str(tmp_path))
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "nada"))
    for key, p in PRESETS.items():
        cfg = Config(provider=key, model="algum-modelo", api_key="k")
        if key == "custom":
            cfg.base_url = "http://localhost:9999/v1"
        chat = build_chat(cfg)
        assert chat.kind == p.kind
        assert chat.online, key


def test_build_chat_local_without_key(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("TICO_HOME", str(tmp_path))
    chat = build_chat(Config(provider="ollama", model=""))
    assert chat.online  # usa o modelo de exemplo
    assert chat.model == "llama3.2"
    assert chat.local
    assert chat.client.base_url == "http://localhost:11434/v1"


def test_build_chat_needs_key_for_cloud(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("TICO_HOME", str(tmp_path))
    assert not build_chat(Config(provider="openai", model="gpt-x", api_key="")).online
    assert not build_chat(Config(provider="openai", model="", api_key="k")).online


def test_unknown_provider_falls_back_to_custom() -> None:
    assert preset("nao-existe") is PRESETS["custom"]


class _Handler(BaseHTTPRequestHandler):
    received = {}

    def do_POST(self):  # noqa: N802
        length = int(self.headers["Content-Length"])
        _Handler.received = {
            "path": self.path,
            "auth": self.headers.get("Authorization"),
            "body": json.loads(self.rfile.read(length)),
        }
        if self.headers.get("Authorization") == "Bearer errada":
            self.send_response(401)
            self.end_headers()
            return
        payload = json.dumps(
            {"choices": [{"message": {"content": '{"fala": "Oi do servidor", "emocao": "feliz"}'}}]}
        ).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *args):
        pass


@pytest.fixture
def local_server():
    server = HTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}/v1"
    server.shutdown()


def test_real_http_roundtrip(local_server) -> None:
    client = OpenAICompatClient(local_server, api_key="segredo")
    data = client.chat("modelo-x", [{"role": "user", "content": "oi"}])
    assert data["choices"][0]["message"]["content"].startswith("{")
    assert _Handler.received["path"] == "/v1/chat/completions"
    assert _Handler.received["auth"] == "Bearer segredo"
    assert _Handler.received["body"]["model"] == "modelo-x"


def test_real_http_errors(local_server) -> None:
    with pytest.raises(ProviderError) as info:
        OpenAICompatClient(local_server, api_key="errada").chat("m", [])
    assert info.value.status == 401
    with pytest.raises(ProviderError) as info:
        OpenAICompatClient("http://127.0.0.1:1/v1").chat("m", [])
    assert info.value.status is None
