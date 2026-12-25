"""O "cérebro" do Tico: estados, humor e movimento.

Este módulo é Python puro (não depende de Qt), para que a personalidade
possa ser testada e evoluída sem abrir nenhuma janela. A interface gráfica
só lê o estado daqui e desenha.

Como o Tico decide o que fazer
------------------------------
Quando o estado atual acaba, ``_choose_next`` dá um "peso" para cada
atividade possível de acordo com o humor (energia, fome, felicidade,
irritação) e a hora do dia, e sorteia uma. Para criar um comportamento
novo, basta adicionar um ``State``, a duração em ``DURATIONS``, frases em
``PHRASES`` e um peso em ``_weights``.
"""

from __future__ import annotations

import random
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

from .companion import Companion, Event, Presence


class State(Enum):
    IDLE = "parado"
    WALK = "andando"
    SLEEP = "dormindo"
    HAPPY = "feliz"
    ANNOYED = "irritado"
    CURIOUS = "curioso"
    DRAGGED = "carregado"
    FALLING = "caindo"
    EAT = "comendo"
    STRETCH = "espreguiçando"
    JUMP = "pulando"


class DayPart(Enum):
    MORNING = "manhã"  # 6h às 11h59
    AFTERNOON = "tarde"  # 12h às 17h59
    EVENING = "noite"  # 18h às 22h59
    LATE_NIGHT = "madrugada"  # 23h às 5h59


def day_part(hour: int) -> DayPart:
    if 6 <= hour < 12:
        return DayPart.MORNING
    if 12 <= hour < 18:
        return DayPart.AFTERNOON
    if 18 <= hour < 23:
        return DayPart.EVENING
    return DayPart.LATE_NIGHT


GREETINGS: dict[DayPart, str] = {
    DayPart.MORNING: "Bom dia! Eu sou o Tico!",
    DayPart.AFTERNOON: "Boa tarde! Eu sou o Tico!",
    DayPart.EVENING: "Boa noite! Eu sou o Tico!",
    DayPart.LATE_NIGHT: "Acordado a essa hora? *bocejo*",
}


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


@dataclass
class Mood:
    """Humor do Tico. Todos os valores vão de 0 a 1."""

    energy: float = 1.0
    happiness: float = 0.7
    annoyance: float = 0.0
    hunger: float = 0.2

    def clamp(self) -> None:
        self.energy = _clamp(self.energy)
        self.happiness = _clamp(self.happiness)
        self.annoyance = _clamp(self.annoyance)
        self.hunger = _clamp(self.hunger)


# Frases curtas que aparecem no balão de fala. Fácil de traduzir/estender.
PHRASES: dict[State, list[str]] = {
    State.HAPPY: ["Hehe!", "Oi!", "Cócegas!", "Squeak!"],
    State.ANNOYED: ["Ei!", "Para com isso!", "Hmpf!"],
    State.CURIOUS: ["Hm?", "O que é isso?", "Ooh!"],
    State.SLEEP: ["Zzz..."],
    State.DRAGGED: ["Uaaa!", "Me solta!", "Wiii!"],
    State.EAT: ["Nham nham!", "Queijinho!", "Hmmm!"],
    State.STRETCH: ["Aaahh...", "*espreguiça*"],
    State.JUMP: ["Iupi!", "Wee!", "Hop!"],
}

HUNGRY_PHRASES = ["Tô com fome...", "Cadê o queijo?", "Minha barriga roncou!"]
GRUMPY_PHRASES = ["Me deixa...", "Hmpf.", "Agora não!"]

# Frases do lado companheiro (prontas, sem IA). Curtas para caber no balão.
EVENT_PHRASES: dict[Event, list[str]] = {
    Event.BREAK: ["Hora da pausa!", "Bora esticar?", "Pausinha?"],
    Event.WATER: ["Hora da água!", "Bebe uma água!", "Glub glub?"],
    Event.BREAK_AND_WATER: ["Pausa e água!"],
    Event.RETURNED: ["Você voltou!", "Oba, voltou!", "Oi de novo!"],
}
LONG_ABSENCE_SECONDS = 2 * 3600
MISSED_YOU_PHRASES = ["Senti saudade!", "Que demora!"]
# Lembretes ficam mais tempo no balão que as falas comuns.
REMINDER_SECONDS = 12.0

# Quanto tempo (segundos) cada estado dura: (mínimo, máximo).
DURATIONS: dict[State, tuple[float, float]] = {
    State.IDLE: (2.0, 5.0),
    State.WALK: (3.0, 8.0),
    State.SLEEP: (8.0, 20.0),
    State.HAPPY: (1.5, 2.5),
    State.ANNOYED: (2.0, 3.5),
    State.CURIOUS: (1.5, 3.0),
    State.DRAGGED: (0.0, 0.0),
    State.FALLING: (0.0, 0.0),
    State.EAT: (3.0, 5.0),
    State.STRETCH: (1.5, 2.0),
    State.JUMP: (0.0, 0.0),  # termina quando ele aterrissa
}

# Estados em que o Tico está no ar e a física cuida dele.
AIRBORNE = (State.DRAGGED, State.FALLING, State.JUMP)


@dataclass
class Brain:
    """Controla o que o Tico está fazendo a cada instante.

    Coordenadas em pixels: ``x`` é a borda esquerda do Tico e ``y`` o topo.
    ``floor_y`` é o "chão" (normalmente logo acima da barra de tarefas).
    ``hour_fn`` devolve a hora atual (0 a 23); nos testes dá para trocar.
    """

    min_x: float
    max_x: float
    floor_y: float
    x: float | None = None
    y: float | None = None
    rng: random.Random = field(default_factory=random.Random)
    hour_fn: Callable[[], int] = field(default=lambda: datetime.now().hour)

    walk_speed: float = 60.0  # px/s
    gravity: float = 1800.0  # px/s²
    jump_speed: float = 520.0  # px/s para cima
    click_annoy_threshold: int = 4  # cliques rápidos até ficar irritado

    state: State = State.IDLE
    direction: int = 1  # 1 = direita, -1 = esquerda
    mood: Mood = field(default_factory=Mood)
    speech: str | None = None
    stay_still: bool = False  # ex.: enquanto conversa, ele não sai andando
    companion: Companion = field(default_factory=Companion)
    quiet: bool = False  # "não perturbe" ou tela cheia: não anda nem puxa papo

    _timer: float = 0.0
    _speech_timer: float = 0.0
    _reminding: bool = False  # há um lembrete no balão: não falar por cima
    _recent_clicks: list[float] = field(default_factory=list)
    _clock: float = 0.0
    _vy: float = 0.0

    def __post_init__(self) -> None:
        if self.x is None:
            self.x = (self.min_x + self.max_x) / 2
        if self.y is None:
            self.y = self.floor_y
        self._enter(State.IDLE)

    # ------------------------------------------------------------------ API
    @property
    def day_part(self) -> DayPart:
        return day_part(self.hour_fn())

    def greeting(self) -> str:
        return GREETINGS[self.day_part]

    def update(self, dt: float) -> None:
        """Avança a simulação ``dt`` segundos."""
        self._clock += dt
        self._update_mood(dt)
        self._update_speech(dt)

        if self.state is State.DRAGGED:
            return
        if self.state in (State.FALLING, State.JUMP):
            self._fall(dt)
            return

        if self.state is State.WALK:
            self._walk(dt)

        self._timer -= dt
        if self._timer <= 0:
            self._finish_current()

    def observe(self, now: float, presence: Presence) -> Event | None:
        """Recebe a presença da pessoa (1 vez por segundo) e reage a ela."""
        event = self.companion.observe(now, presence)
        self._set_quiet(self.companion.do_not_disturb or presence.fullscreen)
        if event is Event.LEFT:
            self.sleep()
        elif event is Event.RETURNED:
            self._welcome_back()
        elif event is not None:
            self._remind(self.rng.choice(EVENT_PHRASES[event]))
        return event

    def set_do_not_disturb(self, on: bool) -> None:
        self.companion.do_not_disturb = on
        self._set_quiet(on)

    def on_click(self) -> None:
        """O usuário clicou no Tico."""
        if self.state in AIRBORNE:
            return
        self._recent_clicks = [t for t in self._recent_clicks if self._clock - t < 3.0]
        self._recent_clicks.append(self._clock)

        if self.state is State.SLEEP:
            self.mood.annoyance += 0.3
            self._enter(State.ANNOYED, speech="Eu tava dormindo!")
        elif self.state is State.EAT:
            self.mood.annoyance += 0.15
            self._enter(State.ANNOYED, speech="Ei, eu tô comendo!")
        elif len(self._recent_clicks) >= self.click_annoy_threshold:
            self.mood.annoyance += 0.25
            self._enter(State.ANNOYED)
        elif self.mood.annoyance > 0.6:
            # Ainda de mau humor: não quer brincar.
            self.mood.annoyance += 0.05
            self._enter(State.ANNOYED, speech=self.rng.choice(GRUMPY_PHRASES))
        else:
            self.mood.happiness += 0.1
            self.mood.annoyance -= 0.1  # carinho acalma
            if self.mood.happiness > 0.85 and self.rng.random() < 0.5:
                self._enter(State.JUMP)
            else:
                self._enter(State.HAPPY)
        self.mood.clamp()

    def feed(self) -> None:
        """O usuário deu um queijinho para o Tico."""
        if self.state in AIRBORNE:
            return
        if self.mood.hunger < 0.1:
            self.say("Tô cheio, obrigado!")
            return
        self.mood.happiness += 0.15
        self.mood.annoyance -= 0.3
        self.mood.clamp()
        self._enter(State.EAT, speech="Queijo! Obrigado!")

    def on_drag_start(self) -> None:
        self._enter(State.DRAGGED)

    def on_drag_move(self, x: float, y: float) -> None:
        if self.state is State.DRAGGED:
            self.x = _clamp(x, self.min_x, self.max_x)
            self.y = min(y, self.floor_y)

    def on_drag_end(self) -> None:
        if self.state is not State.DRAGGED:
            return
        self._vy = 0.0
        if self.y < self.floor_y:
            self._enter(State.FALLING)
        else:
            self._enter(State.IDLE)

    def on_cursor_near(self) -> None:
        """O cursor do mouse chegou perto: o Tico fica curioso."""
        if self.quiet:
            return
        if self.state in (State.IDLE, State.WALK) and self.rng.random() < 0.5:
            self._enter(State.CURIOUS, auto=True)

    def express(self, state: State, speech: str | None = None) -> None:
        """Mostra uma emoção vinda de fora (ex.: da conversa com a IA)."""
        if self.state in AIRBORNE:
            if speech:
                self.say(speech)
            return
        if state is State.HAPPY:
            self.mood.happiness += 0.05
        elif state is State.ANNOYED:
            self.mood.annoyance += 0.1
        self.mood.clamp()
        self._enter(state, speech=speech)

    def sleep(self) -> None:
        """Manda o Tico dormir (ex.: pelo menu)."""
        if self.state not in AIRBORNE:
            self._enter(State.SLEEP)

    def wake_up(self) -> None:
        """Acorda o Tico com carinho (sem deixá-lo irritado)."""
        if self.state is State.SLEEP:
            self._enter(State.STRETCH, speech="Bom dia!")

    def set_bounds(self, min_x: float, max_x: float, floor_y: float) -> None:
        """Atualiza os limites (ex.: resolução da tela mudou)."""
        self.min_x, self.max_x, self.floor_y = min_x, max_x, floor_y
        self.x = _clamp(self.x, min_x, max_x)
        self.y = min(self.y, floor_y)

    def say(self, text: str, seconds: float = 2.5) -> None:
        self.speech = text
        self._speech_timer = seconds
        self._reminding = False

    # ------------------------------------------------------------- interno
    def _set_quiet(self, on: bool) -> None:
        if on and not self.quiet:
            self.speech = None
            self._reminding = False
            if self.state is State.WALK:
                self._enter(State.IDLE)
        self.quiet = on

    def _welcome_back(self) -> None:
        long = self.companion.last_absence >= LONG_ABSENCE_SECONDS
        phrases = MISSED_YOU_PHRASES if long else EVENT_PHRASES[Event.RETURNED]
        self.mood.happiness += 0.1
        self.mood.clamp()
        self._remind(self.rng.choice(phrases), seconds=5.0)

    def _remind(self, text: str, seconds: float = REMINDER_SECONDS) -> None:
        if self.state not in AIRBORNE:
            self._enter(State.HAPPY, speech=text)
        self.say(text, seconds)
        self._reminding = True

    def _enter(self, state: State, speech: str | None = None, auto: bool = False) -> None:
        """Muda de estado. ``auto`` = decisão dele, não resposta a uma ação sua:
        nesse caso ele não fala por cima de um lembrete nem no modo quieto."""
        self.state = state
        low, high = DURATIONS[state]
        self._timer = self.rng.uniform(low, high)

        if state is State.WALK:
            self.direction = self.rng.choice((-1, 1))
        if state is State.JUMP:
            self._vy = -self.jump_speed
        if speech is None and state in PHRASES:
            speech = self.rng.choice(PHRASES[state])
        if auto and (self.quiet or self._reminding):
            return
        if speech:
            self.say(speech)

    def _finish_current(self) -> None:
        if self.state is State.SLEEP:
            if self.mood.energy < 0.9:
                # Continua dormindo até recuperar a energia.
                self._timer = 3.0
                return
            self._enter(State.STRETCH, auto=True)  # sempre se espreguiça ao acordar
            return
        if self.state is State.EAT:
            self.mood.hunger = 0.0
            self.mood.energy += 0.2
            self.mood.happiness += 0.1
            self.mood.clamp()
        self._choose_next()

    def _weights(self) -> dict[State, float]:
        """Quanto o Tico "quer" fazer cada coisa agora."""
        m = self.mood
        night = self.day_part in (DayPart.EVENING, DayPart.LATE_NIGHT)
        tiredness = 1.0 - m.energy

        weights = {
            State.WALK: 3.0 * m.energy * (1.0 - 0.5 * m.annoyance),
            State.IDLE: 2.0 + m.annoyance * 2,
            State.CURIOUS: 0.6 * m.energy,
            State.JUMP: 1.2 * max(0.0, m.happiness - 0.6) * m.energy,
            State.EAT: 4.0 * max(0.0, m.hunger - 0.5),
            State.STRETCH: 0.3 * tiredness,
            State.SLEEP: 3.0 * max(0.0, tiredness - 0.5) * (2.0 if night else 1.0),
        }
        if self.quiet:
            weights[State.WALK] = weights[State.JUMP] = 0.0
        return weights

    def _choose_next(self) -> None:
        if self.mood.energy < 0.15:
            self._enter(State.SLEEP, auto=True)
            return
        weights = self._weights()
        states = list(weights)
        choice = self.rng.choices(states, weights=[weights[s] for s in states])[0]

        speech = None
        if self.mood.hunger > 0.7 and choice is not State.EAT and self.rng.random() < 0.4:
            speech = self.rng.choice(HUNGRY_PHRASES)
        self._enter(choice, speech=speech, auto=True)

    def _walk(self, dt: float) -> None:
        if self.stay_still:
            return
        self.x += self.direction * self.walk_speed * dt
        if self.x <= self.min_x:
            self.x, self.direction = self.min_x, 1
        elif self.x >= self.max_x:
            self.x, self.direction = self.max_x, -1

    def _fall(self, dt: float) -> None:
        self._vy += self.gravity * dt
        self.y += self._vy * dt
        if self.y >= self.floor_y:
            self.y, self._vy = self.floor_y, 0.0
            landed_from_jump = self.state is State.JUMP
            self._enter(State.IDLE, speech=None if landed_from_jump else "Ufa!", auto=True)

    def _update_mood(self, dt: float) -> None:
        m = self.mood
        night = self.day_part is DayPart.LATE_NIGHT
        drain = 2.0 if night else 1.0  # de madrugada ele cansa mais rápido

        if self.state is State.SLEEP:
            m.energy += 0.05 * dt
            m.hunger += 0.001 * dt
        elif self.state in (State.WALK, State.JUMP):
            m.energy -= 0.01 * dt * drain
            m.hunger += 0.004 * dt
        else:
            m.energy -= 0.003 * dt * drain
            m.hunger += 0.002 * dt
        m.annoyance -= 0.02 * dt  # a irritação passa com o tempo
        if m.hunger > 0.8:
            m.happiness -= 0.005 * dt  # fome deixa ele chateado
        m.clamp()

    def _update_speech(self, dt: float) -> None:
        if self.speech is None:
            return
        self._speech_timer -= dt
        if self._speech_timer <= 0:
            self.speech = None
            self._reminding = False
