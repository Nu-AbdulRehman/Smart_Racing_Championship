from srace.engine.bus import EventBus, GameEvent, GameEventType
from srace.fx.audio import load_sfx_config
from srace.fx.sfx_director import SFXDirector


class FakeSounds:
    def __init__(self) -> None:
        self.config = load_sfx_config()
        self.played = []
        self.loops = set()

    def play(self, sound_key, variant=None, stereo=(1.0, 1.0)) -> None:
        self.played.append((sound_key, variant, stereo))

    def start_loop(self, loop_key, sound_key, stereo=(1.0, 1.0)) -> None:
        self.loops.add(loop_key)

    def stop_loop(self, loop_key) -> None:
        self.loops.discard(loop_key)


def make_director(locate=None):
    bus = EventBus()
    sounds = FakeSounds()
    director = SFXDirector(bus, sounds, player_id=0, locate=locate)

    return bus, sounds, director


def publish(bus, kind, racer_id=0, **payload) -> None:
    bus.publish(GameEvent(kind, 0.0, racer_id, payload))


def played_keys(sounds) -> list:
    return [entry[0] for entry in sounds.played]


def test_mapped_events_play_their_sounds():
    bus, sounds, _ = make_director()

    publish(bus, GameEventType.ROAD_BLOCKED, None)
    publish(bus, GameEventType.LAP_COMPLETE)
    publish(bus, GameEventType.TICK)

    assert played_keys(sounds) == ["road_blocked", "lap_complete"]


def test_checkpoint_pitch_rises_through_the_lap():
    bus, sounds, _ = make_director()

    for index in (0, 5, 11):
        publish(bus, GameEventType.CHECKPOINT_PASSED, index=index, count=12)

    assert [entry[1] for entry in sounds.played] == [0, 1, 2]


def test_fuel_low_repeats_for_player_until_refuel():
    bus, sounds, director = make_director()
    publish(bus, GameEventType.FUEL_LOW, racer_id=2)
    publish(bus, GameEventType.FUEL_LOW)

    director.update(2.1)
    director.update(2.0)
    assert played_keys(sounds).count("fuel_low") == 3

    publish(bus, GameEventType.REFUEL_END)
    director.update(5.0)
    assert played_keys(sounds).count("fuel_low") == 3


def test_cheer_only_for_player_on_podium():
    bus, sounds, _ = make_director()

    publish(bus, GameEventType.RACER_FINISHED, racer_id=1, position=1)
    publish(bus, GameEventType.RACER_FINISHED, position=4)
    publish(bus, GameEventType.RACER_FINISHED, position=2)

    assert played_keys(sounds) == ["crowd_cheer"]


def test_nitro_and_refuel_loops_follow_events():
    bus, sounds, _ = make_director()

    publish(bus, GameEventType.NITRO_START, racer_id=3)
    publish(bus, GameEventType.REFUEL_START, racer_id=3)
    assert sounds.loops == {("turbo", 3), ("pour", 3)}

    publish(bus, GameEventType.NITRO_END, racer_id=3)
    publish(bus, GameEventType.REFUEL_END, racer_id=3)
    assert sounds.loops == set()


def test_opponent_sounds_are_panned():
    def locate(racer_id: int) -> tuple:
        return 0.0, 1280.0, 0.0

    bus, sounds, _ = make_director(locate)
    publish(bus, GameEventType.OIL_SPILL, racer_id=2)

    assert sounds.played[0][2] == (1.0, 0.0)


def test_lab_steps_rise_with_progress():
    _, sounds, director = make_director()

    director.lab_step("visit", 0.0)
    director.lab_step("swap", 0.99)
    director.lab_step("unknown", 0.5)

    assert sounds.played == [("lab_visit", 0, (1.0, 1.0)), ("lab_swap", 2, (1.0, 1.0))]
