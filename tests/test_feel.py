from fractions import Fraction
from random import Random

import pytest

from musictools.feel import (
    EIGHTH,
    SIXTEENTH,
    humanize_notes,
    random_offset,
    swing_notes,
    swing_time,
    vary_velocity,
)
from musictools.midi import TICKS_PER_BEAT, Note

F = Fraction
FINE_GRID = [F(k, 96) for k in range(4 * 96)]  # a bar, in 1/96ths of a beat


def test_swing_at_50_changes_nothing() -> None:
    for unit in (SIXTEENTH, EIGHTH):
        assert [swing_time(t, 50, unit) for t in FINE_GRID] == FINE_GRID


def test_swing_at_66_puts_offbeat_16ths_on_the_triplet() -> None:
    for beat in range(4):
        assert swing_time(beat, 66) == beat
        assert swing_time(beat + F(1, 4), 66) == beat + F(1, 3)
        assert swing_time(beat + F(1, 2), 66) == beat + F(1, 2)
        assert swing_time(beat + F(3, 4), 66) == beat + F(5, 6)


def test_swing_on_8ths() -> None:
    assert swing_time(F(1, 2), 66, EIGHTH) == F(2, 3)
    assert swing_time(1, 66, EIGHTH) == 1
    assert swing_time(F(1, 4), 66, EIGHTH) == F(1, 3)  # a 16th between moves in proportion


@pytest.mark.parametrize(("amount", "offbeat"), [(54, F(13, 48)), (58, F(7, 24)), (75, F(3, 8))])
def test_swing_amounts_round_to_the_mpc_grid(amount: int, offbeat: Fraction) -> None:
    assert swing_time(F(1, 4), amount) == offbeat


@pytest.mark.parametrize("amount", range(50, 76))
def test_swing_never_reorders_times(amount: int) -> None:
    swung = [swing_time(t, amount) for t in FINE_GRID]

    assert swung == sorted(set(swung))
    assert all(0 <= t < 4 for t in swung)


@pytest.mark.parametrize(
    ("amount", "unit", "error", "message"),
    [
        (49, SIXTEENTH, ValueError, "swing must be from 50 to 75"),
        (76, SIXTEENTH, ValueError, "swing must be from 50 to 75"),
        (60.0, SIXTEENTH, TypeError, "swing must be an int"),
        (True, SIXTEENTH, TypeError, "swing must be an int"),
        (60, F(1, 3), ValueError, r"16ths \(1/4 beat\) or 8ths"),
    ],
)
def test_bad_swing_is_refused(
    amount: int, unit: Fraction, error: type[Exception], message: str
) -> None:
    with pytest.raises(error, match=message):
        swing_time(0, amount, unit)


def test_swing_works_on_plain_notes() -> None:
    melody = [Note(60, 0, F(1, 4)), Note(62, F(1, 4), F(1, 4)), Note(64, F(1, 2), F(1, 2), 80)]

    assert swing_notes(melody, 50) == melody
    assert swing_notes(melody, 66) == [
        Note(60, 0, F(1, 3)),
        Note(62, F(1, 3), F(1, 6)),
        Note(64, F(1, 2), F(1, 2), 80),
    ]


def test_vary_velocity_stays_in_range() -> None:
    rng = Random(1)
    loud = [vary_velocity(125, rng, 10) for _ in range(200)]
    soft = [vary_velocity(3, rng, 10) for _ in range(200)]

    assert max(loud) == 127
    assert min(soft) == 1
    assert all(115 <= v <= 127 for v in loud)
    assert vary_velocity(90, rng, 0) == 90
    with pytest.raises(ValueError, match="spread must not be negative"):
        vary_velocity(90, rng, -1)


def test_random_offsets_are_whole_ticks_within_the_spread() -> None:
    rng = Random(2)
    offsets = [random_offset(rng, F(1, 48)) for _ in range(500)]

    assert all(abs(o) <= F(1, 48) for o in offsets)
    assert all((o * TICKS_PER_BEAT).denominator == 1 for o in offsets)
    assert len(set(offsets)) > 10
    assert random_offset(rng, F(0)) == 0
    with pytest.raises(ValueError, match="spread must not be negative"):
        random_offset(rng, F(-1, 48))


def test_humanize_notes_keeps_notes_in_the_clip() -> None:
    notes = [Note(60, 0, F(1, 2), 126), Note(62, 2, F(1, 2), 2), Note(64, 4 - F(1, 480), F(1, 480))]
    varied = humanize_notes(notes, Random(3), velocity_spread=8, timing_spread=F(1, 24), length=4)

    assert [n.pitch for n in varied] == [60, 62, 64]
    assert [n.duration for n in varied] == [n.duration for n in notes]
    assert all(0 <= n.start < 4 for n in varied)
    assert all(1 <= n.velocity <= 127 for n in varied)
    assert abs(varied[1].start - 2) <= F(1, 24)


def test_humanize_notes_is_seeded_and_neutral_without_spread() -> None:
    notes = [Note(60 + k, F(k, 2), F(1, 2)) for k in range(16)]

    def run(seed: int) -> list[Note]:
        return humanize_notes(notes, Random(seed), velocity_spread=6, timing_spread=F(1, 48))

    assert run(5) == run(5)
    assert run(5) != run(6)
    assert humanize_notes(notes, Random(5)) == notes
