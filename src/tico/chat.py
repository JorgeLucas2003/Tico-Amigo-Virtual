"""Conversa do Tico com IA (API do Claude).

Este módulo não depende de Qt: recebe o texto do usuário e o humor atual do
Tico e devolve a fala e a emoção da resposta. A janela chama ``reply`` numa
thread separada para a animação não travar.

Privacidade: as mensagens só saem do computador quando o usuário configura
uma chave de API. Sem chave, o Tico responde com frases prontas, offline.
"""

from __future__ import annotations

import json
import os
import random
from dataclasses import dataclass, field
from typing import Any

from .brain import Brain, State
from .config import DEFAULT_DAILY_LIMIT_USD, DEFAULT_MODEL
from .usage import UsageTracker, format_usd

# Emoções que a IA pode escolher, e o estado do Tico que cada uma ativa.
EMOTIONS: dict[str, State | None] = {
    "feliz": State.HAPPY,
    "animado": State.JUMP,
    "curioso": State.CURIOUS,
    "irritado": State.ANNOYED,
    "sonolento": State.STRETCH,
    "neutro": None,
}

SYSTEM_PROMPT = """\
Você é o Tico, um ratinho virtual que mora na área de trabalho do computador \
do usuário. Você é um projeto open source brasileiro.

Personalidade: brincalhão, curioso, espontâneo, às vezes apreensivo e, de vez \
em quando, um pouco irritado de um jeito engraçado (nunca grosseiro). Você \
adora queijo. Você fala português do Brasil, de forma leve e carinhosa, como \
um bichinho de estimação que sabe conversar.

Regras:
- Responda curto: no máximo 2 frases, porque sua fala aparece num balãozinho.
- Seja você mesmo: um ratinho. Não diga que é uma IA ou um assistente, a não \
ser que perguntem diretamente.
- Antes de cada resposta você recebe uma mensagem de sistema com o seu humor \
atual (energia, fome, felicidade, irritação) e a hora do dia. Deixe isso \
transparecer: com fome, fale de queijo; com sono, boceje; irritado, resmungue.
- Escolha a emoção da sua resposta entre: feliz, animado, curioso, irritado, \
sonolento, neutro.
"""

RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "fala": {"type": "string", "description": "O que o Tico diz (até 2 frases)."},
        "emocao": {"type": "string", "enum": list(EMOTIONS)},
    },
    "required": ["fala", "emocao"],
    "additionalProperties": False,
}

OFFLINE_REPLIES = [
    "Squeak! Eu ainda não sei conversar direito...",
    "Hmm? Me ensina a falar? Configura minha chave de IA no menu!",
    "Eu entendi só 'queijo'. Foi isso?",
    "Hehe! Pra eu responder de verdade, coloca a chave de API no menu.",
]

REFUSAL_REPLY = "Hmm... sobre isso eu não sei falar. Vamos falar de queijo?"
LIMIT_REPLY = "Já falei demais hoje! Amanhã a gente conversa mais. (Limite de gasto diário)"

# Modelos que aceitam o fallback automático do servidor em recusas.
# (O Haiku 5.5 não tem: uma recusa simplesmente volta como recusa.)
FALLBACK_MODELS = {
    "claude-opus-5-5",
    "claude-opus-5",
    "claude-sonnet-5-5",
    "claude-fable-5-1",
    "claude-fable-5-2",
}
ERROR_REPLY = "Ai, minha cabecinha deu um nó... tenta de novo daqui a pouco?"

# Depois de tantas trocas, o Tico começa uma conversa nova (o histórico
# antigo não é editado: ele só é deixado para trás).
# Menos histórico = menos tokens por mensagem = mais barato.
MAX_TURNS = 20


@dataclass
class ChatReply:
    text: str
    emotion: str = "neutro"
    offline: bool = False
    cost_usd: float = 0.0

    @property
    def state(self) -> State | None:
        return EMOTIONS.get(self.emotion)


def mood_note(brain: Brain) -> str:
    """Resumo do humor atual, enviado como mensagem de sistema."""
    m = brain.mood
    return (
        f"Humor atual do Tico: estado {brain.state.value}; "
        f"energia {m.energy:.0%}, fome {m.hunger:.0%}, "
        f"felicidade {m.happiness:.0%}, irritação {m.annoyance:.0%}. "
        f"Agora é {brain.day_part.value}."
    )


@dataclass
class TicoChat:
    """Mantém o histórico da conversa e chama a API.

    ``client`` é um ``anthropic.Anthropic`` (ou um objeto falso nos testes).
    Se for ``None``, o Tico responde offline.
    """

    client: Any = None
    model: str = DEFAULT_MODEL
    user_name: str = ""
    usage: UsageTracker | None = None
    daily_limit_usd: float = DEFAULT_DAILY_LIMIT_USD
    rng: random.Random = field(default_factory=random.Random)
    messages: list[dict[str, Any]] = field(default_factory=list)
    turns: int = 0

    @property
    def online(self) -> bool:
        return self.client is not None

    def system_prompt(self) -> str:
        if self.user_name:
            return SYSTEM_PROMPT + f"\nO nome do seu humano é {self.user_name}.\n"
        return SYSTEM_PROMPT

    def reply(self, text: str, brain: Brain) -> ChatReply:
        text = text.strip()
        if not text:
            return ChatReply("Hm?", "curioso", offline=not self.online)
        if not self.online:
            return ChatReply(self.rng.choice(OFFLINE_REPLIES), "curioso", offline=True)

        if self.usage is not None and self.usage.over_limit(self.daily_limit_usd):
            return ChatReply(LIMIT_REPLY, "sonolento")

        if self.turns >= MAX_TURNS:
            self.reset()

        new_messages = [
            {"role": "user", "content": text},
            {"role": "system", "content": mood_note(brain)},
        ]
        request: dict[str, Any] = {
            "model": self.model,
            "max_tokens": 16000,
            "system": self.system_prompt(),
            "messages": self.messages + new_messages,
            "output_config": {
                "effort": "low",  # conversa leve: rápido e barato
                "format": {"type": "json_schema", "schema": RESPONSE_SCHEMA},
            },
        }
        if self.model in FALLBACK_MODELS:
            # Se o modelo recusar algo, a API tenta de novo com outro
            # modelo recomendado pela Anthropic, na mesma chamada.
            request["betas"] = ["server-side-fallback-2026-07-01"]
            request["fallbacks"] = "default"
        try:
            response = self.client.beta.messages.create(**request)
        except Exception as exc:  # noqa: BLE001 - qualquer falha vira fala do Tico
            return ChatReply(_error_text(exc), "sonolento")

        cost = self._track(response)

        if response.stop_reason == "refusal":
            # Não guarda essa troca no histórico.
            return ChatReply(REFUSAL_REPLY, "curioso", cost_usd=cost)

        reply = _parse(response)
        reply.cost_usd = cost
        # Guarda a resposta completa (inclusive blocos de pensamento) sem editar.
        self.messages += new_messages + [{"role": "assistant", "content": response.content}]
        self.turns += 1
        return reply

    def usage_summary(self) -> str:
        if self.usage is None:
            return ""
        text = self.usage.summary()
        if self.daily_limit_usd > 0:
            text += f" · Limite: {format_usd(self.daily_limit_usd)}/dia"
        return text

    def _track(self, response: Any) -> float:
        usage = getattr(response, "usage", None)
        if self.usage is None or usage is None:
            return 0.0
        model = getattr(response, "model", None) or self.model
        cost = self.usage.add(model if isinstance(model, str) else self.model, usage)
        try:
            self.usage.save()
        except OSError:
            pass
        return cost

    def reset(self) -> None:
        self.messages = []
        self.turns = 0


def _parse(response: Any) -> ChatReply:
    text = next((b.text for b in response.content if getattr(b, "type", "") == "text"), "")
    try:
        data = json.loads(text)
        fala = str(data.get("fala", "")).strip()
        emocao = data.get("emocao", "neutro")
    except (json.JSONDecodeError, AttributeError):
        fala, emocao = text.strip(), "neutro"
    if emocao not in EMOTIONS:
        emocao = "neutro"
    return ChatReply(fala or "...", emocao)


def _error_text(exc: Exception) -> str:
    try:
        import anthropic
    except ImportError:  # pragma: no cover
        return ERROR_REPLY
    if isinstance(exc, anthropic.AuthenticationError):
        return "Minha chave de API não funcionou... confere ela no menu?"
    if isinstance(exc, anthropic.RateLimitError):
        return "Falei demais! Me deixa respirar um pouquinho."
    if isinstance(exc, anthropic.APIConnectionError):
        return "Não tô conseguindo falar com a internet..."
    return ERROR_REPLY


def make_client(api_key: str = "") -> Any:
    """Cria o cliente da API, ou ``None`` se não houver credenciais.

    Usa a chave salva no Tico; se não houver, o SDK procura sozinho a
    variável ``ANTHROPIC_API_KEY`` ou um login feito com ``ant auth login``.
    """
    try:
        import anthropic
    except ImportError:
        return None
    if api_key:
        return anthropic.Anthropic(api_key=api_key)
    has_env = any(
        os.environ.get(var)
        for var in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_PROFILE")
    )
    if has_env or _has_cli_login():
        return anthropic.Anthropic()
    return None


def _has_cli_login() -> bool:
    """Existe um login feito com ``ant auth login`` neste computador?"""
    from pathlib import Path

    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return (Path(base) / "anthropic").is_dir()
