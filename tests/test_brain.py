import random

import pytest

from tico.brain import Brain, DayPart, State, day_part


@pytest.fixture
def brain() -> Brain:
    return Brain(min_x=0, max_x=500, floor_y=300, rng=random.Random(42), hour_fn=lambda: 15)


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
    brain.mood.happiness = 0.5  # sem pulos de alegria no meio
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


# ---------------------------------------------------------- personalidade


def test_day_parts() -> None:
    assert day_part(7) is DayPart.MORNING
    assert day_part(12) is DayPart.AFTERNOON
    assert day_part(20) is DayPart.EVENING
    assert day_part(23) is DayPart.LATE_NIGHT
    assert day_part(3) is DayPart.LATE_NIGHT


def test_greeting_depends_on_time() -> None:
    morning = Brain(min_x=0, max_x=500, floor_y=300, hour_fn=lambda: 8)
    late = Brain(min_x=0, max_x=500, floor_y=300, hour_fn=lambda: 2)
    assert morning.greeting().startswith("Bom dia")
    assert "bocejo" in late.greeting()


def test_hunger_grows_over_time(brain: Brain) -> None:
    before = brain.mood.hunger
    run(brain, 60)
    assert brain.mood.hunger > before


def test_feeding_makes_him_eat_and_ends_hunger(brain: Brain) -> None:
    brain.mood.hunger = 0.9
    brain.feed()
    assert brain.state is State.EAT
    run(brain, 6)
    assert brain.state is not State.EAT
    assert brain.mood.hunger < 0.1


def test_refuses_food_when_full(brain: Brain) -> None:
    brain.mood.hunger = 0.0
    brain.feed()
    assert brain.state is not State.EAT
    assert brain.speech == "Tô cheio, obrigado!"


def test_food_calms_him_down(brain: Brain) -> None:
    brain.mood.annoyance = 0.8
    brain.mood.hunger = 0.5
    brain.feed()
    assert brain.mood.annoyance < 0.8


def test_clicking_while_eating_annoys_him(brain: Brain) -> None:
    brain.mood.hunger = 0.5
    brain.feed()
    brain.on_click()
    assert brain.state is State.ANNOYED


def test_hungry_tico_goes_eat_by_himself(brain: Brain) -> None:
    brain.mood.hunger = 1.0
    states = set()
    for _ in range(30):
        brain._choose_next()
        states.add(brain.state)
    assert State.EAT in states


def test_very_happy_click_can_make_him_jump() -> None:
    jumped = False
    for seed in range(20):
        b = Brain(min_x=0, max_x=500, floor_y=300, rng=random.Random(seed), hour_fn=lambda: 15)
        b.mood.happiness = 0.95
        b.on_click()
        if b.state is State.JUMP:
            jumped = True
            break
    assert jumped


def test_jump_goes_up_and_lands(brain: Brain) -> None:
    brain._enter(State.JUMP)
    brain.update(0.05)
    assert brain.y < 300
    run(brain, 2)
    assert brain.y == 300
    assert brain.state is not State.JUMP


def test_stretches_after_waking_up(brain: Brain) -> None:
    brain.sleep()
    brain.mood.energy = 1.0
    brain._timer = 0
    brain.update(0.01)
    assert brain.state is State.STRETCH


def test_wake_up_from_menu_stretches(brain: Brain) -> None:
    brain.sleep()
    brain.wake_up()
    assert brain.state is State.STRETCH


def test_grumpy_tico_refuses_to_play(brain: Brain) -> None:
    brain.mood.annoyance = 0.9
    brain.on_click()
    assert brain.state is State.ANNOYED


def test_sleeps_more_at_night() -> None:
    def sleep_count(hour: int) -> int:
        b = Brain(min_x=0, max_x=500, floor_y=300, rng=random.Random(1), hour_fn=lambda: hour)
        b.mood.energy = 0.25
        count = 0
        for _ in range(400):
            b._choose_next()
            count += b.state is State.SLEEP
        return count

    assert sleep_count(2) > sleep_count(15)


def test_long_simulation_stays_sane(brain: Brain) -> None:
    seen = set()
    for _ in range(int(3600 / 0.1)):  # 1 hora
        brain.update(0.1)
        seen.add(brain.state)
        assert 0 <= brain.x <= 500
        assert brain.y <= 300
    assert {State.WALK, State.EAT, State.SLEEP} <= seen
