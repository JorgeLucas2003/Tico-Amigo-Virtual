import random

import pytest

from tico.brain import Brain, State


@pytest.fixture
def brain() -> Brain:
    return Brain(min_x=0, max_x=500, floor_y=300, rng=random.Random(42))


def run(brain: Brain, seconds: float, dt: float = 1 / 30) -> None:
    for _ in range(int(seconds / dt)):
        brain.update(dt)


def test_starts_idle_on_the_floor(brain: Brain) -> None:
    assert brain.state is State.IDLE
    assert brain.y == 300
    assert brain.x == 250


def test_accepts_zero_as_position() -> None:
    b = Brain(min_x=0, max_x=500, floor_y=300, x=0, y=0)
    assert b.x == 0


def test_never_walks_off_screen(brain: Brain) -> None:
    run(brain, 120)
    assert 0 <= brain.x <= 500
    assert brain.y == 300


def test_click_makes_him_happy(brain: Brain) -> None:
    before = brain.mood.happiness
    brain.on_click()
    assert brain.state is State.HAPPY
    assert brain.mood.happiness > before
    assert brain.speech


def test_too_many_clicks_annoy_him(brain: Brain) -> None:
    for _ in range(brain.click_annoy_threshold):
        brain.on_click()
    assert brain.state is State.ANNOYED
    assert brain.mood.annoyance > 0


def test_clicking_while_asleep_annoys_him(brain: Brain) -> None:
    brain.sleep()
    brain.on_click()
    assert brain.state is State.ANNOYED
    assert brain.speech == "Eu tava dormindo!"


def test_drag_and_fall_back_to_floor(brain: Brain) -> None:
    brain.on_drag_start()
    brain.on_drag_move(100, 50)
    assert (brain.x, brain.y) == (100, 50)
    brain.on_drag_end()
    assert brain.state is State.FALLING
    run(brain, 2)
    assert brain.y == 300
    assert brain.state is not State.FALLING


def test_drag_is_clamped_to_screen(brain: Brain) -> None:
    brain.on_drag_start()
    brain.on_drag_move(9999, 9999)
    assert brain.x == 500
    assert brain.y == 300


def test_gets_tired_and_sleeps(brain: Brain) -> None:
    brain.mood.energy = 0.1
    brain._timer = 0
    brain.update(0.01)
    assert brain.state is State.SLEEP
    run(brain, 30)
    assert brain.mood.energy > 0.1


def test_annoyance_fades(brain: Brain) -> None:
    brain.mood.annoyance = 1.0
    run(brain, 60)
    assert brain.mood.annoyance == 0.0


def test_speech_disappears(brain: Brain) -> None:
    brain.say("Oi", seconds=1)
    run(brain, 1.5)
    assert brain.speech is None or brain.speech != "Oi"


def test_set_bounds_keeps_him_inside(brain: Brain) -> None:
    brain.set_bounds(0, 100, 200)
    assert brain.x <= 100
    assert brain.y <= 200
