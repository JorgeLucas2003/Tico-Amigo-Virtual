"""O "cérebro" do Tico: estados, humor e movimento.

Este módulo é Python puro (não depende de Qt), para que a personalidade
possa ser testada e evoluída sem abrir nenhuma janela. A interface gráfica
só lê o estado daqui e desenha.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from enum import Enum


class State(Enum):
    IDLE = "parado"
    WALK = "andando"
    SLEEP = "dormindo"
    HAPPY = "feliz"
    ANNOYED = "irritado"
    CURIOUS = "curioso"
    DRAGGED = "carregado"
    FALLING = "caindo"


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


@dataclass
class Mood:
    """Humor do Tico. Todos os valores vão de 0 a 1."""

    energy: float = 1.0
    happiness: float = 0.7
    annoyance: float = 0.0

    def clamp(self) -> None:
        self.energy = _clamp(self.energy)
        self.happiness = _clamp(self.happiness)
        self.annoyance = _clamp(self.annoyance)


# Frases curtas que aparecem no balão de fala. Fácil de traduzir/estender.
PHRASES: dict[State, list[str]] = {
    State.HAPPY: ["Hehe!", "Oi!", "Cócegas!", "Squeak!"],
    State.ANNOYED: ["Ei!", "Para com isso!", "Hmpf!"],
    State.CURIOUS: ["Hm?", "O que é isso?", "Ooh!"],
    State.SLEEP: ["Zzz..."],
    State.DRAGGED: ["Uaaa!", "Me solta!", "Wiii!"],
}


@dataclass
class Brain:
    """Controla o que o Tico está fazendo a cada instante.

    Coordenadas em pixels: ``x`` é a borda esquerda do Tico e ``y`` o topo.
    ``floor_y`` é o "chão" (normalmente logo acima da barra de tarefas).
    """

    min_x: float
    max_x: float
    floor_y: float
    x: float | None = None
    y: float | None = None
    rng: random.Random = field(default_factory=random.Random)

    walk_speed: float = 60.0  # px/s
    gravity: float = 1800.0  # px/s²
    click_annoy_threshold: int = 4  # cliques rápidos até ficar irritado

    state: State = State.IDLE
    direction: int = 1  # 1 = direita, -1 = esquerda
    mood: Mood = field(default_factory=Mood)
    speech: str | None = None

    _timer: float = 0.0
    _speech_timer: float = 0.0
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
    def update(self, dt: float) -> None:
        """Avança a simulação ``dt`` segundos."""
        self._clock += dt
        self._update_mood(dt)
        self._update_speech(dt)

        if self.state is State.DRAGGED:
            return
        if self.state is State.FALLING:
            self._fall(dt)
            return

        if self.state is State.WALK:
            self._walk(dt)

        self._timer -= dt
        if self._timer <= 0:
            self._choose_next()

    def on_click(self) -> None:
        """O usuário clicou no Tico."""
        if self.state in (State.DRAGGED, State.FALLING):
            return
        self._recent_clicks = [t for t in self._recent_clicks if self._clock - t < 3.0]
        self._recent_clicks.append(self._clock)

        if self.state is State.SLEEP:
            self.mood.annoyance += 0.3
            self._enter(State.ANNOYED, speech="Eu tava dormindo!")
        elif len(self._recent_clicks) >= self.click_annoy_threshold:
            self.mood.annoyance += 0.25
            self._enter(State.ANNOYED)
        else:
            self.mood.happiness += 0.1
            self._enter(State.HAPPY)
        self.mood.clamp()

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
        if self.state in (State.IDLE, State.WALK) and self.rng.random() < 0.5:
            self._enter(State.CURIOUS)

    def sleep(self) -> None:
        """Manda o Tico dormir (ex.: pelo menu)."""
        if self.state not in (State.DRAGGED, State.FALLING):
            self._enter(State.SLEEP)

    def wake_up(self) -> None:
        """Acorda o Tico com carinho (sem deixá-lo irritado)."""
        if self.state is State.SLEEP:
            self._enter(State.HAPPY, speech="Bom dia!")

    def set_bounds(self, min_x: float, max_x: float, floor_y: float) -> None:
        """Atualiza os limites (ex.: resolução da tela mudou)."""
        self.min_x, self.max_x, self.floor_y = min_x, max_x, floor_y
        self.x = _clamp(self.x, min_x, max_x)
        self.y = min(self.y, floor_y)

    def say(self, text: str, seconds: float = 2.5) -> None:
        self.speech = text
        self._speech_timer = seconds

    # ------------------------------------------------------------- interno
    def _enter(self, state: State, speech: str | None = None) -> None:
        self.state = state
        durations = {
            State.IDLE: (2.0, 5.0),
            State.WALK: (3.0, 8.0),
            State.SLEEP: (8.0, 20.0),
            State.HAPPY: (1.5, 2.5),
            State.ANNOYED: (2.0, 3.5),
            State.CURIOUS: (1.5, 3.0),
            State.DRAGGED: (0.0, 0.0),
            State.FALLING: (0.0, 0.0),
        }
        low, high = durations[state]
        self._timer = self.rng.uniform(low, high)

        if state is State.WALK:
            self.direction = self.rng.choice((-1, 1))
        if speech is None and state in PHRASES:
            speech = self.rng.choice(PHRASES[state])
        if speech:
            self.say(speech)

    def _choose_next(self) -> None:
        if self.state is State.SLEEP and self.mood.energy < 0.9:
            # Continua dormindo até recuperar a energia.
            self._timer = 3.0
            return
        if self.mood.energy < 0.2:
            self._enter(State.SLEEP)
            return
        roll = self.rng.random()
        if roll < 0.55:
            self._enter(State.WALK)
        elif roll < 0.9:
            self._enter(State.IDLE)
        else:
            self._enter(State.CURIOUS)

    def _walk(self, dt: float) -> None:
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
            self._enter(State.IDLE, speech="Ufa!")

    def _update_mood(self, dt: float) -> None:
        if self.state is State.SLEEP:
            self.mood.energy += 0.05 * dt
        elif self.state is State.WALK:
            self.mood.energy -= 0.01 * dt
        else:
            self.mood.energy -= 0.003 * dt
        self.mood.annoyance -= 0.02 * dt  # a irritação passa com o tempo
        self.mood.clamp()

    def _update_speech(self, dt: float) -> None:
        if self.speech is None:
            return
        self._speech_timer -= dt
        if self._speech_timer <= 0:
            self.speech = None
