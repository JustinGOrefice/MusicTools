from fractions import Fraction

import pytest

from musictools.drums import ACCENT, GHOST, NORMAL, DrumPattern, Hit, Instrument, repeat

F = Fraction
KICK, SNARE, HAT = Instrument.KICK, Instrument.SNARE, Instrument.CLOSED_HAT


def test_instruments_are_named_as_in_step_notation() -> None:
    assert Instrument.named("kick") is KICK
    assert Instrument.named(" Open-Hat ") is Instrument.OPEN_HAT
    assert Instrument.named("hat") is HAT
    assert Instrument.named("Cowbell") is Instrument.COWBELL
    with pytest.raises(ValueError, match=r"unknown instrument 'gong'; choose one of: kick, "):
        Instrument.named("gong")


def test_hit_defaults_and_exact_positions() -> None:
    hit = Hit(F(1, 3))

    assert hit.position == F(1, 3)
    assert hit.velocity == NORMAL
    assert isinstance(Hit(2).position, Fraction)
    assert (GHOST, NORMAL, ACCENT) == (50, 100, 127)


@pytest.mark.parametrize(
    ("make", "error", "message"),
    [  # some deliberately wrong types
        (lambda: Hit(-1), ValueError, "position must not be negative"),
        (lambda: Hit(0.5), TypeError, "position must be an int or a Fraction"),  # type: ignore[arg-type]
        (lambda: Hit(True), TypeError, "position must be an int or a Fraction"),
        (lambda: Hit(0, 0), ValueError, "velocity must be from 1 to 127"),
        (lambda: Hit(0, 128), ValueError, "velocity must be from 1 to 127"),
        (lambda: Hit(0, 100.0), TypeError, "velocity must be an int"),  # type: ignore[arg-type]
    ],
)
def test_bad_hits_are_refused(make: object, error: type[Exception], message: str) -> None:
    with pytest.raises(error, match=message):
        make()  # type: ignore[operator]


def test_pattern_sorts_hits_and_keeps_instrument_order() -> None:
    pattern = DrumPattern(1, {SNARE: [Hit(3), Hit(1)], KICK: [Hit(0)], HAT: []})

    assert pattern.instruments == (SNARE, KICK, HAT)
    assert pattern.hits(SNARE) == (Hit(1), Hit(3))
    assert pattern.hits(HAT) == ()
    assert pattern.hits(Instrument.CRASH) == ()
    assert pattern.length == 4
    assert pattern.bars == 1


def test_patterns_compare_by_value() -> None:
    assert DrumPattern(1, {KICK: [Hit(0)]}) == DrumPattern(1, {KICK: (Hit(0),)})
    assert DrumPattern(1, {KICK: [Hit(0)]}) != DrumPattern(2, {KICK: [Hit(0)]})


@pytest.mark.parametrize(
    ("make", "error", "message"),
    [  # some deliberately wrong types
        (lambda: DrumPattern(0, {}), ValueError, "bars must be at least 1"),
        (lambda: DrumPattern(1.0, {}), TypeError, "bars must be an int"),  # type: ignore[arg-type]
        (lambda: DrumPattern(1, {KICK: [Hit(4)]}), ValueError, "kick hit at beat 4 is past"),
        (lambda: DrumPattern(1, {KICK: [Hit(1), Hit(1, 50)]}), ValueError, "two kick hits at"),
        (lambda: DrumPattern(1, {"kick": [Hit(0)]}), TypeError, "keyed by Instrument"),  # type: ignore[dict-item]
        (lambda: DrumPattern(1, {KICK: [0]}), TypeError, "hits must be Hit values"),  # type: ignore[list-item]
    ],
)
def test_bad_patterns_are_refused(make: object, error: type[Exception], message: str) -> None:
    with pytest.raises(error, match=message):
        make()  # type: ignore[operator]


def test_repeat_loops_a_pattern_out() -> None:
    one_bar = DrumPattern(1, {KICK: [Hit(0, ACCENT)], SNARE: [Hit(1), Hit(3)]})
    four_bars = repeat(one_bar, 4)

    assert four_bars.bars == 4
    assert [h.position for h in four_bars.hits(KICK)] == [0, 4, 8, 12]
    assert [h.position for h in four_bars.hits(SNARE)] == [1, 3, 5, 7, 9, 11, 13, 15]
    assert {h.velocity for h in four_bars.hits(KICK)} == {ACCENT}


def test_repeat_cuts_the_last_loop_short() -> None:
    two_bars = DrumPattern(2, {KICK: [Hit(0), Hit(6)], HAT: []})
    three_bars = repeat(two_bars, 3)

    assert [h.position for h in three_bars.hits(KICK)] == [0, 6, 8]
    assert three_bars.instruments == (KICK, HAT)
    assert [h.position for h in repeat(two_bars, 1).hits(KICK)] == [0]


def test_repeat_refuses_bad_lengths() -> None:
    with pytest.raises(ValueError, match="bars must be at least 1"):
        repeat(DrumPattern(1, {KICK: [Hit(0)]}), 0)
