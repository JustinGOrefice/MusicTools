import math
from fractions import Fraction

import pytest

from musictools.melody import Grid, MotifSettings, generate_motif, generate_phrase
from musictools.theory import Key

F = Fraction
F_SHARP_MINOR = Key.parse("F# minor")
JERSEY_CLUB = (0, F(1, 2), 1, F(3, 2), 2, F(11, 4))  # where its stabs start in each bar


def test_the_range_starts_at_the_tonic_in_the_octave() -> None:
    assert MotifSettings().pitch_range(F_SHARP_MINOR) == (66, 78)  # F#3 to F#4
    assert MotifSettings(octave=1, span=7).pitch_range(Key.parse("C major")) == (36, 43)


def test_a_tonic_outside_midi_is_named() -> None:
    with pytest.raises(ValueError, match=r"^B in octave 8 is outside the MIDI range, C-2 to G8"):
        MotifSettings(octave=8).pitch_range(Key.parse("B major"))


@pytest.mark.parametrize(("octave", "message"), [(8, "past the top of the MIDI range"),
                                                  (-3, "outside the MIDI range")])  # fmt: skip
def test_a_range_outside_midi_is_refused(octave: int, message: str) -> None:
    settings = MotifSettings(octave=octave)

    with pytest.raises(ValueError, match=message):
        settings.pitch_range(F_SHARP_MINOR)
    with pytest.raises(ValueError, match=message):
        generate_motif(F_SHARP_MINOR, 1, settings)
    with pytest.raises(ValueError, match=message):
        generate_phrase(F_SHARP_MINOR, 1, settings=settings)


@pytest.mark.parametrize(
    ("changes", "error", "message"),
    [
        ({"bars": 3}, ValueError, "bars must be 1 or 2, not 3"),
        ({"bars": 0}, ValueError, "bars must be 1 or 2"),
        ({"bars": True}, TypeError, "bars must be an int"),
        ({"grid": "16th"}, TypeError, "grid must be a Grid"),
        ({"density": 0}, ValueError, "density must be more than 0 and at most 1"),
        ({"density": 1.5}, ValueError, "density must be more than 0"),
        ({"density": math.nan}, ValueError, "density must be more than 0"),
        ({"density": "0.5"}, TypeError, "density must be a number from 0 to 1"),
        ({"syncopation": -0.1}, ValueError, "syncopation must be from 0 to 1"),
        ({"syncopation": math.inf}, ValueError, "syncopation must be from 0 to 1"),
        ({"octave": 3.0}, TypeError, "octave must be an int"),
        ({"span": 6}, ValueError, "span must be from 7 to 24, not 6"),
        ({"span": 25}, ValueError, "span must be from 7 to 24"),
        ({"span": 12.0}, TypeError, "span must be an int"),
        ({"leaps": 1.2}, ValueError, "leaps must be from 0 to 1"),
        ({"largest_leap": 2}, ValueError, "largest_leap must be from 3 to 12, not 2"),
        ({"largest_leap": 13}, ValueError, "largest_leap must be from 3 to 12"),
        ({"largest_leap": 7.0}, TypeError, "largest_leap must be an int"),
        ({"repeats": None}, TypeError, "repeats must be a number"),
        ({"arpeggio": -1}, ValueError, "arpeggio must be from 0 to 1"),
        ({"leaps": 0.6, "repeats": 0.6}, ValueError, "add up to at most 1, not 1.2"),
        ({"leaps": 0.5, "arpeggio": 0.6}, ValueError, "leaps, repeats and arpeggio must add"),
        ({"staccato": 2}, ValueError, "staccato must be from 0 to 1"),
        ({"legato": 1}, TypeError, "legato must be True or False, not 1"),
        ({"legato": "yes"}, TypeError, "legato must be True or False"),
        ({"ostinato": 1}, TypeError, "ostinato must be True or False, not 1"),
        ({"ostinato": None}, TypeError, "ostinato must be True or False, not None"),
        ({"starts_on": [0, 2]}, TypeError,
         r"starts_on must be a tuple of ints or Fractions of a beat, not \[0, 2\]"),
        ({"starts_on": None}, TypeError, "starts_on must be a tuple of ints or Fractions"),
        ({"starts_on": (0, True)}, TypeError, "starts_on must be a tuple of ints or Fractions"),
        ({"starts_on": (0.5, 2)}, TypeError, "starts_on must be a tuple of ints or Fractions"),
        ({"starts_on": ("1", 2)}, TypeError, "starts_on must be a tuple of ints or Fractions"),
        ({"starts_on": (F(-1, 4), 2)}, ValueError,
         "starts_on must hold times in a bar, from 0 to less than 4 beats, not -1/4"),
        ({"starts_on": (0, 4)}, ValueError, "starts_on must hold times in a bar, .* not 4$"),
        ({"starts_on": (0, F(7, 3))}, ValueError,
         "starts_on must hold steps of the 16th grid, not 7/3"),
        ({"grid": Grid.TRIPLET, "starts_on": (0, F(5, 2))}, ValueError,
         "starts_on must hold steps of the triplet grid, not 5/2"),
        # no time after the middle, where a new ending starts
        ({"starts_on": (0, F(1, 2), 1, F(7, 4))}, ValueError,
         "starts_on must hold a time in each half of the bar, not only 0, 1/2, 1, 7/4$"),
        ({"starts_on": (2, 3)}, ValueError, "starts_on must hold a time in each half of the bar"),
    ],
)  # fmt: skip
def test_bad_settings_are_refused(
    changes: dict[str, object], error: type[Exception], message: str
) -> None:
    with pytest.raises(error, match=message):
        MotifSettings(**changes)  # type: ignore[arg-type]  # deliberately wrong types


def test_settings_take_fractions_and_ints() -> None:
    settings = MotifSettings(density=F(1, 2), syncopation=1, leaps=0, repeats=F(1, 3))  # type: ignore[arg-type]  # any real number works

    assert generate_motif(F_SHARP_MINOR, 1, settings).notes


def test_every_move_can_be_given_away() -> None:
    settings = MotifSettings(leaps=0.25, repeats=0.25, arpeggio=0.5)

    assert generate_motif(F_SHARP_MINOR, 1, settings).notes


def test_legato_is_off_by_default() -> None:
    assert MotifSettings().legato is False
    assert MotifSettings(legato=True).legato is True


def test_ostinato_is_off_unless_asked_for() -> None:
    assert MotifSettings().ostinato is False
    assert MotifSettings(ostinato=True).ostinato is True


def test_a_note_may_start_on_any_step_by_default() -> None:
    assert MotifSettings().starts_on == ()


def test_starts_on_takes_times_in_ints_and_fractions() -> None:
    assert MotifSettings(starts_on=JERSEY_CLUB).starts_on == JERSEY_CLUB
    assert MotifSettings(starts_on=(1, F(5, 2))) == MotifSettings(starts_on=(F(1), F(5, 2)))
    assert MotifSettings(grid=Grid.TRIPLET, starts_on=(F(1, 3), F(8, 3))).starts_on


@pytest.mark.parametrize(
    ("grid", "starts_on"),
    [
        (Grid.EIGHTH, (F(1, 2), F(5, 2))),
        (Grid.SIXTEENTH, (0, 2)),
        (Grid.QUARTER_TRIPLET, (0, 2)),
    ],
)
def test_starts_on_may_name_as_little_as_a_time_in_each_half_of_the_bar(
    grid: Grid, starts_on: tuple[int | Fraction, ...]
) -> None:
    settings = MotifSettings(grid=grid, starts_on=starts_on)

    assert generate_motif(F_SHARP_MINOR, 1, settings).notes
    assert generate_phrase(F_SHARP_MINOR, 1, bars=8, settings=settings).notes
