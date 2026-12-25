"""Lembretes, ausência e "não perturbe", com relógio de mentira."""

import random

import pytest

from tico.brain import AIRBORNE, Brain, State
from tico.companion import Companion, Event, Presence
from tico.presence import elapsed_ms, read_presence


class Person:
    """Simula uma pessoa no PC, observada uma vez por segundo."""

    def __init__(self, companion: Companion) -> None:
        self.companion = companion
        self.now = 1000.0
        self.idle = 0.0
        self._look()

    def _look(self, **kw) -> Event | None:
        return self.companion.observe(self.now, Presence(idle_seconds=self.idle, **kw))

    def use(self, seconds: int, **kw) -> list[Event]:
        return self._pass(seconds, active=True, **kw)

    def leave(self, seconds: int, **kw) -> list[Event]:
        return self._pass(seconds, active=False, **kw)

    def suspend(self, seconds: float) -> None:
        self.now += seconds

    def _pass(self, seconds: int, active: bool, **kw) -> list[Event]:
        events = []
        for _ in range(seconds):
            self.now += 1
            self.idle = 0.0 if active else self.idle + 1
            events.append(self._look(**kw))
        return [e for e in events if e]


def person(break_minutes: float = 0, water_minutes: float = 0) -> Person:
    return Person(Companion(break_minutes=break_minutes, water_minutes=water_minutes))


def test_break_reminder_once_per_interval() -> None:
    p = person(break_minutes=1)
    assert p.use(59) == []
    assert p.use(1) == [Event.BREAK]
    assert p.use(59) == []
    assert p.use(1) == [Event.BREAK]


def test_one_minute_test_with_hands_off_reminds_only_once() -> None:
    p = person(break_minutes=1)
    assert p.leave(299) == [Event.BREAK]


def test_reminders_off() -> None:
    assert person().use(4 * 3600) == []


def test_close_reminders_are_merged() -> None:
    p = person(break_minutes=50, water_minutes=60)
    assert p.use(3 * 50 * 60) == [Event.BREAK_AND_WATER] * 3


def test_distant_reminders_stay_separate() -> None:
    p = person(break_minutes=40, water_minutes=60)
    assert p.use(61 * 60) == [Event.BREAK, Event.WATER]


def test_leaving_and_coming_back() -> None:
    p = person()
    p.use(10)
    assert p.leave(299) == []
    assert p.leave(301) == [Event.LEFT]
    assert p.use(30) == [Event.RETURNED]
    assert p.companion.last_absence == pytest.approx(601)


def test_absence_counts_as_a_break() -> None:
    p = person(break_minutes=10)
    p.use(9 * 60)
    p.leave(6 * 60)
    assert p.use(9 * 60) == [Event.RETURNED]
    assert p.use(60) == [Event.BREAK]


def test_suspended_pc_is_an_absence_not_usage() -> None:
    p = person(break_minutes=50, water_minutes=60)
    p.use(45 * 60)
    p.suspend(8 * 3600)
    assert p.use(49 * 60) == [Event.RETURNED]


def test_short_suspension_is_not_counted() -> None:
    p = person(break_minutes=3)
    p.use(60)
    p.suspend(200)
    assert p.use(100) == []


def test_typing_the_password_is_not_back_yet() -> None:
    p = person()
    p.leave(600, locked=True)
    assert p.use(10, locked=True) == []
    assert p.use(1) == [Event.RETURNED]


def test_do_not_disturb_is_silent_and_does_not_pile_up() -> None:
    p = person(break_minutes=1, water_minutes=1)
    p.companion.do_not_disturb = True
    assert p.use(600) + p.leave(600) + p.use(600) == []
    p.companion.do_not_disturb = False
    assert p.use(59) == []
    assert p.use(1) == [Event.BREAK_AND_WATER]


def test_fullscreen_holds_a_single_reminder() -> None:
    p = person(break_minutes=1)
    assert p.use(600, fullscreen=True) == []
    assert p.use(30) == [Event.BREAK]


def test_changing_the_interval_restarts_the_count() -> None:
    p = person(break_minutes=50)
    p.use(40 * 60)
    p.companion.set_break(1)
    assert p.use(59) == []
    assert p.use(1) == [Event.BREAK]


# ------------------------------------------------------------ no cérebro
@pytest.fixture
def brain() -> Brain:
    b = Brain(min_x=0, max_x=500, floor_y=300, rng=random.Random(3), hour_fn=lambda: 15)
    b.companion = Companion(break_minutes=1, water_minutes=0)
    return b


def live(brain: Brain, start: int, seconds: int, idle_from: int | None = None, **kw) -> list[str]:
    """Vive ``seconds`` segundos e devolve cada fala nova."""
    said = []
    for s in range(start, start + seconds):
        idle = 0 if idle_from is None else s - idle_from
        brain.observe(s, Presence(idle_seconds=idle, **kw))
        for _ in range(10):
            before = brain.speech
            brain.update(0.1)
            if brain.speech and brain.speech != before:
                said.append(brain.speech)
    return said


def test_reminder_stays_readable(brain: Brain) -> None:
    live(brain, 0, 60)
    brain.observe(60, Presence())
    text = brain.speech
    assert text
    for _ in range(100):  # 10 s fazendo outras coisas, sem falar por cima
        brain.update(0.1)
        assert brain.speech == text
    for _ in range(30):
        brain.update(0.1)
    assert brain.speech != text


def test_naps_when_you_leave_and_greets_you_back(brain: Brain) -> None:
    live(brain, 0, 301, idle_from=0)
    assert brain.state is State.SLEEP
    before = brain.mood.happiness
    brain.observe(301, Presence())
    assert brain.state is State.HAPPY
    assert brain.speech
    assert brain.mood.happiness > before


def test_quiet_brain_neither_talks_nor_walks(brain: Brain) -> None:
    brain.set_do_not_disturb(True)
    brain.mood.hunger = 0.9
    x = brain.x
    assert live(brain, 0, 600) == []
    assert brain.x == x
    brain.on_click()  # mas ainda responde a quem mexe com ele
    assert brain.speech


def test_fullscreen_is_quiet_then_normal(brain: Brain) -> None:
    assert live(brain, 0, 120, fullscreen=True) == []
    assert brain.quiet
    brain.observe(120, Presence())
    assert not brain.quiet
    assert brain.speech


def test_talks_again_after_quiet_cut_a_reminder(brain: Brain) -> None:
    live(brain, 0, 60)
    brain.observe(60, Presence())
    brain.set_do_not_disturb(True)
    assert brain.speech is None
    brain.set_do_not_disturb(False)
    brain.companion.set_break(0)
    assert live(brain, 61, 300)


def test_reminder_does_not_drop_him_from_your_hand(brain: Brain) -> None:
    live(brain, 0, 60)
    brain.on_drag_start()
    brain.observe(60, Presence())
    assert brain.state in AIRBORNE
    assert brain.speech != "Uaaa!"


# ------------------------------------------------------------ no sistema
def test_tick_counter_wraps_around() -> None:
    assert elapsed_ms(5000, 2000) == 3000
    assert elapsed_ms(500, 0xFFFFFFFF - 499) == 1000
    assert elapsed_ms(1000, 1016) == 0


def test_read_presence_works_here() -> None:
    assert read_presence().idle_seconds >= 0
