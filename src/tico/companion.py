"""O lado companheiro do Tico: lembretes e perceber quando você some e volta.

Python puro, sem Qt e sem IA. Uma vez por segundo a janela conta o que viu
(``Presence``) e ``Companion.observe`` responde com um ``Event`` quando há algo
a fazer. As frases e a animação ficam no ``brain.py``.

Privacidade: a única coisa observada é *há quanto tempo* não há mouse nem
teclado (veja ``presence.py``), nunca o que foi digitado ou clicado.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

# Tanto tempo sem mexer no PC = a pessoa saiu (e já descansou).
AWAY_SECONDS = 5 * 60
# Sem mexer por mais que isso, o tempo para de contar para os lembretes.
ACTIVE_SECONDS = 90
# Intervalo maior que isso entre duas observações = o PC estava suspenso.
MAX_STEP_SECONDS = 30
# Se um lembrete toca e o outro já passou desta fração, os dois saem juntos.
MERGE_FRACTION = 0.8


class Event(Enum):
    BREAK = "pausa"
    WATER = "água"
    BREAK_AND_WATER = "pausa e água"
    LEFT = "sumiu"
    RETURNED = "voltou"


@dataclass(frozen=True)
class Presence:
    """O que a janela sabe sobre a pessoa neste instante."""

    idle_seconds: float = 0.0  # tempo sem mouse nem teclado
    fullscreen: bool = False  # jogo, vídeo ou apresentação em tela cheia
    locked: bool = False  # tela bloqueada


@dataclass
class Companion:
    """Decide quando lembrar. Intervalos em minutos (0 = desligado)."""

    break_minutes: float = 50
    water_minutes: float = 60
    do_not_disturb: bool = False
    away: bool = False
    last_absence: float = 0.0  # duração (s) da última ausência

    _break_used: float = 0.0  # segundos de uso desde a última pausa
    _water_used: float = 0.0
    _last_now: float | None = None
    _last_seen: float = 0.0  # quando a pessoa mexeu no PC pela última vez

    def set_break(self, minutes: float) -> None:
        self.break_minutes, self._break_used = minutes, 0.0

    def set_water(self, minutes: float) -> None:
        self.water_minutes, self._water_used = minutes, 0.0

    def observe(self, now: float, presence: Presence) -> Event | None:
        """``now`` é um relógio em segundos que nunca anda para trás."""
        if self._last_now is None:
            self._last_now = self._last_seen = now
        step = now - self._last_now
        self._last_now = now

        # Com a tela bloqueada, digitar a senha ainda não conta como "voltou".
        previous = self._last_seen
        if not presence.locked:
            self._last_seen = max(previous, now - presence.idle_seconds)
        absence = self._last_seen - previous
        idle = now - self._last_seen

        event = None
        if absence >= AWAY_SECONDS:  # inclui o PC voltando da suspensão
            self._rested(absence)
            self.away = False
            self.last_absence = absence
            event = Event.RETURNED
        elif idle >= AWAY_SECONDS and not self.away:
            self.away = True
            event = Event.LEFT

        if self.do_not_disturb:
            # Recomeça do zero depois, sem despejar lembretes acumulados.
            self._break_used = self._water_used = 0.0
            return None

        if idle < ACTIVE_SECONDS and step <= MAX_STEP_SECONDS:
            self._break_used += step
            self._water_used += step

        if presence.fullscreen or presence.locked:
            return None  # o lembrete vencido espera a tela cheia acabar
        if event is None and not self.away:
            event = self._due_reminder()
        return event

    def _rested(self, absence: float) -> None:
        self._break_used = 0.0
        if absence >= self.water_minutes * 60:
            self._water_used = 0.0

    def _due_reminder(self) -> Event | None:
        pause = self._progress(self._break_used, self.break_minutes)
        water = self._progress(self._water_used, self.water_minutes)
        if max(pause, water) < 1:
            return None
        pause_now, water_now = pause >= MERGE_FRACTION, water >= MERGE_FRACTION
        if pause_now:
            self._break_used = 0.0
        if water_now:
            self._water_used = 0.0
        if pause_now and water_now:
            return Event.BREAK_AND_WATER
        return Event.BREAK if pause_now else Event.WATER

    @staticmethod
    def _progress(used: float, minutes: float) -> float:
        return used / (minutes * 60) if minutes > 0 else 0.0
