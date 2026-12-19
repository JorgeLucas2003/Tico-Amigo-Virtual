"""Conversa do Tico com IA (Claude ou qualquer IA compatível com OpenAI).

Este módulo não depende de Qt: recebe o texto do usuário e o humor atual do
Tico e devolve a fala e a emoção da resposta. A janela chama ``reply`` numa
thread separada para a animação não travar.

Privacidade: as mensagens só saem do computador quando o usuário configura
uma IA na internet. Com uma IA local (Ollama, LM Studio) nada sai do
computador. Sem IA configurada, o Tico responde com frases prontas, offline.
"""

from __future__ import annotations

import json
import os
import random
import re
from dataclasses import dataclass, field
from typing import Any

from .brain import Brain, State
from .config import DEFAULT_DAILY_LIMIT_USD, DEFAULT_MODEL, Config
from .memory import Memory
from .providers import OpenAICompatClient, ProviderError, preset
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
- Antes de cada resposta você recebe uma nota com o seu humor \
atual (energia, fome, felicidade, irritação) e a hora do dia. Deixe isso \
transparecer: com fome, fale de queijo; com sono, boceje; irritado, resmungue.
- Escolha a emoção da sua resposta entre: feliz, animado, curioso, irritado, \
sonolento, neutro.
- Memória: se o humano contar algo importante e duradouro sobre ele (nome, \
gostos, família, bichos, trabalho, datas especiais), escreva em "lembrar" uma \
frase curta em terceira pessoa, como "Gosta de pizza". Se não houver nada \
novo para lembrar, deixe "lembrar" vazio. Nunca guarde senhas ou dados \
sensíveis.
"""

# IAs compatíveis com OpenAI nem sempre aceitam resposta estruturada, então
# o formato é pedido no texto e a leitura da resposta é tolerante.
JSON_INSTRUCTIONS = """
Responda SEMPRE e SOMENTE com um objeto JSON neste formato, sem nada antes ou depois:
{"fala": "o que o Tico diz",
 "emocao": "feliz|animado|curioso|irritado|sonolento|neutro",
 "lembrar": "fato curto para lembrar, ou vazio"}
"""

RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "fala": {"type": "string", "description": "O que o Tico diz (até 2 frases)."},
        "emocao": {"type": "string", "enum": list(EMOTIONS)},
        "lembrar": {
            "type": "string",
            "description": "Fato curto e duradouro sobre o humano para lembrar, ou vazio.",
        },
    },
    "required": ["fala", "emocao", "lembrar"],
    "additionalProperties": False,
}

OFFLINE_REPLIES = [
    "Squeak! Eu ainda não sei conversar direito...",
    "Hmm? Me ensina a falar? Configura uma IA pra mim no menu!",
    "Eu entendi só 'queijo'. Foi isso?",
    "Hehe! Pra eu responder de verdade, escolhe uma IA no menu.",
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
    remember: str = ""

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
    """Mantém o histórico da conversa e chama a IA.

    ``client`` é um ``anthropic.Anthropic`` quando ``kind`` é ``"anthropic"``,
    ou um ``OpenAICompatClient`` quando ``kind`` é ``"openai"`` (ou objetos
    falsos nos testes). Se for ``None``, o Tico responde offline.
    ``priced`` diz se o preço do modelo é conhecido (só os da Anthropic);
    ``local`` marca IAs que rodam no computador do usuário (custo zero).
    """

    client: Any = None
    model: str = DEFAULT_MODEL
    kind: str = "anthropic"
    local: bool = False
    user_name: str = ""
    usage: UsageTracker | None = None
    daily_limit_usd: float = DEFAULT_DAILY_LIMIT_USD
    memory: Memory | None = None
    rng: random.Random = field(default_factory=random.Random)
    messages: list[dict[str, Any]] = field(default_factory=list)
    turns: int = 0

    @property
    def online(self) -> bool:
        return self.client is not None

    def system_prompt(self) -> str:
        prompt = SYSTEM_PROMPT
        if self.user_name:
            prompt += f"\nO nome do seu humano é {self.user_name}.\n"
        if self.memory is not None:
            prompt += self.memory.prompt_text()
        return prompt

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

        if self.kind == "openai":
            reply = self._reply_openai(text, brain)
        else:
            reply = self._reply_anthropic(text, brain)
        self._remember(text, reply)
        return reply

    def _remember(self, text: str, reply: ChatReply) -> None:
        if self.memory is None:
            return
        try:
            self.memory.log("voce", text)
            self.memory.log("tico", reply.text)
            if reply.remember:
                self.memory.add_fact(reply.remember)
        except Exception:  # noqa: BLE001 - memória nunca derruba a conversa
            pass

    def _reply_anthropic(self, text: str, brain: Brain) -> ChatReply:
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

        cost = self._track(getattr(response, "model", None), getattr(response, "usage", None))

        if response.stop_reason == "refusal":
            # Não guarda essa troca no histórico.
            return ChatReply(REFUSAL_REPLY, "curioso", cost_usd=cost)

        reply = _parse(response)
        reply.cost_usd = cost
        # Guarda a resposta completa (inclusive blocos de pensamento) sem editar.
        self.messages += new_messages + [{"role": "assistant", "content": response.content}]
        self.turns += 1
        return reply

    def _reply_openai(self, text: str, brain: Brain) -> ChatReply:
        # O humor vai junto da mensagem do usuário: funciona em qualquer modelo.
        new_messages = [{"role": "user", "content": f"({mood_note(brain)})\n{text}"}]
        messages = (
            [{"role": "system", "content": self.system_prompt() + JSON_INSTRUCTIONS}]
            + self.messages
            + new_messages
        )
        try:
            data = self.client.chat(self.model, messages)
            choice = data["choices"][0]
            content = choice.get("message", {}).get("content") or ""
        except ProviderError as exc:
            return ChatReply(_provider_error_text(exc, self.local), "sonolento")
        except (KeyError, IndexError, TypeError, AttributeError):
            return ChatReply(ERROR_REPLY, "sonolento")

        raw_usage = data.get("usage") or {}
        usage = _TokenUsage(
            input_tokens=int(raw_usage.get("prompt_tokens") or 0),
            output_tokens=int(raw_usage.get("completion_tokens") or 0),
        )
        cost = self._track(data.get("model"), usage)

        if choice.get("finish_reason") == "content_filter" or not content.strip():
            return ChatReply(REFUSAL_REPLY, "curioso", cost_usd=cost)

        reply = parse_reply_text(content)
        reply.cost_usd = cost
        self.messages += new_messages + [{"role": "assistant", "content": content}]
        self.turns += 1
        return reply

    def usage_summary(self) -> str:
        if self.usage is None:
            return ""
        text = self.usage.summary()
        if self.daily_limit_usd > 0:
            text += f" · Limite: {format_usd(self.daily_limit_usd)}/dia"
        return text

    def _track(self, model: Any, usage: Any) -> float:
        if self.usage is None or usage is None:
            return 0.0
        model = model if isinstance(model, str) and model else self.model
        priced = self.kind == "anthropic" and not self.local
        cost = self.usage.add(model, usage, priced=priced)
        try:
            self.usage.save()
        except OSError:
            pass
        return cost

    def reset(self) -> None:
        self.messages = []
        self.turns = 0


@dataclass
class _TokenUsage:
    input_tokens: int = 0
    output_tokens: int = 0


def _parse(response: Any) -> ChatReply:
    text = next((b.text for b in response.content if getattr(b, "type", "") == "text"), "")
    return parse_reply_text(text)


def parse_reply_text(text: str) -> ChatReply:
    """Lê ``{"fala": ..., "emocao": ...}`` de forma tolerante.

    Aceita JSON puro, JSON dentro de ```blocos``` ou no meio do texto. Se não
    achar JSON, usa o texto inteiro como fala.
    """
    data: Any = None
    candidates = [text.strip()]
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        candidates.append(match.group(0))
    for candidate in candidates:
        try:
            data = json.loads(candidate)
            break
        except json.JSONDecodeError:
            continue
    remember = ""
    if isinstance(data, dict) and "fala" in data:
        fala = str(data.get("fala", "")).strip()
        emocao = data.get("emocao", "neutro")
        remember = str(data.get("lembrar") or "").strip()
    else:
        fala = re.sub(r"^```\w*|```$", "", text.strip()).strip()
        emocao = "neutro"
    if emocao not in EMOTIONS:
        emocao = "neutro"
    return ChatReply(fala or "...", emocao, remember=remember)


def _provider_error_text(exc: ProviderError, local: bool) -> str:
    if exc.status in (401, 403):
        return "Minha chave de API não funcionou... confere ela no menu?"
    if exc.status == 429:
        return "Falei demais! Me deixa respirar um pouquinho."
    if exc.status == 404:
        return "Não achei esse modelo de IA... confere o nome dele no menu?"
    if exc.status is None:
        if local:
            return "Não achei a IA do computador... ela está aberta?"
        return "Não tô conseguindo falar com a internet..."
    return ERROR_REPLY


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


def build_chat(
    config: Config, usage: UsageTracker | None = None, memory: Memory | None = None
) -> TicoChat:
    """Monta a conversa a partir da configuração salva."""
    p = preset(config.provider)
    if p.kind == "anthropic":
        client = make_client(config.api_key)
    else:
        base_url = config.base_url or p.base_url
        model = config.model or p.model_hint
        ready = bool(base_url and model) and (bool(config.api_key) or not p.needs_key)
        client = OpenAICompatClient(base_url, config.api_key) if ready else None
    return TicoChat(
        client=client,
        model=config.model or p.model_hint or DEFAULT_MODEL,
        kind=p.kind,
        local=p.local,
        user_name=config.user_name,
        usage=usage,
        daily_limit_usd=config.daily_limit_usd,
        memory=memory,
    )
