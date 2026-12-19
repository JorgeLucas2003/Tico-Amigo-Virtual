"""Provedores de IA que o Tico sabe usar.

O Tico conversa com dois "tipos" de API:

- ``anthropic``: a API do Claude, pelo SDK oficial (com resposta estruturada).
- ``openai``: qualquer serviço compatível com a API de chat da OpenAI. Isso
  cobre a própria OpenAI, Google Gemini, Groq, OpenRouter, DeepSeek e IAs que
  rodam no seu computador, como Ollama e LM Studio (grátis e offline).

Para adicionar um provedor novo compatível com OpenAI, basta uma entrada em
``PRESETS`` com o endereço da API.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Preset:
    name: str
    kind: str  # "anthropic" ou "openai"
    base_url: str = ""
    needs_key: bool = True
    local: bool = False  # roda no computador do usuário: grátis e privado
    model_hint: str = ""  # exemplo de modelo, mostrado na configuração
    key_url: str = ""  # onde criar a chave


PRESETS: dict[str, Preset] = {
    "anthropic": Preset(
        "Anthropic (Claude)",
        "anthropic",
        model_hint="claude-haiku-5-5",
        key_url="https://platform.claude.com/",
    ),
    "openai": Preset(
        "OpenAI (ChatGPT)",
        "openai",
        "https://api.openai.com/v1",
        key_url="https://platform.openai.com/api-keys",
    ),
    "gemini": Preset(
        "Google Gemini",
        "openai",
        "https://generativelanguage.googleapis.com/v1beta/openai",
        key_url="https://aistudio.google.com/apikey",
    ),
    "groq": Preset(
        "Groq",
        "openai",
        "https://api.groq.com/openai/v1",
        key_url="https://console.groq.com/keys",
    ),
    "openrouter": Preset(
        "OpenRouter (vários modelos)",
        "openai",
        "https://openrouter.ai/api/v1",
        key_url="https://openrouter.ai/keys",
    ),
    "deepseek": Preset(
        "DeepSeek",
        "openai",
        "https://api.deepseek.com/v1",
        key_url="https://platform.deepseek.com/api_keys",
    ),
    "ollama": Preset(
        "Ollama (local, grátis)",
        "openai",
        "http://localhost:11434/v1",
        needs_key=False,
        local=True,
        model_hint="llama3.2",
        key_url="https://ollama.com/download",
    ),
    "lmstudio": Preset(
        "LM Studio (local, grátis)",
        "openai",
        "http://localhost:1234/v1",
        needs_key=False,
        local=True,
        key_url="https://lmstudio.ai/",
    ),
    "custom": Preset("Outro (compatível com OpenAI)", "openai", needs_key=False),
}

DEFAULT_PROVIDER = "anthropic"


def preset(provider: str) -> Preset:
    return PRESETS.get(provider, PRESETS["custom"])


class ProviderError(Exception):
    """Falha ao falar com um provedor compatível com OpenAI."""

    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


# Assinatura da função que faz o POST: (url, headers, corpo) -> resposta JSON.
PostFn = Callable[[str, dict[str, str], dict[str, Any]], dict[str, Any]]


def _http_post(url: str, headers: dict[str, str], body: dict[str, Any]) -> dict[str, Any]:
    data = json.dumps(body).encode("utf-8")
    request = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise ProviderError(f"HTTP {exc.code}", status=exc.code) from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise ProviderError(f"Sem conexão: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise ProviderError("Resposta inválida") from exc


@dataclass
class OpenAICompatClient:
    """Cliente mínimo para APIs de chat compatíveis com a OpenAI."""

    base_url: str
    api_key: str = ""
    post: PostFn = _http_post

    def chat(self, model: str, messages: list[dict[str, Any]]) -> dict[str, Any]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        url = self.base_url.rstrip("/") + "/chat/completions"
        return self.post(url, headers, {"model": model, "messages": messages})
