from fractions import Fraction
from itertools import pairwise
from random import Random

import pytest

from musictools.melody import MotifSettings, chord_pitch_classes, pitch, stable_pitch_classes, walk
from musictools.melody.rhythm import is_strong_beat
from musictools.theory import SCALES, Key, Scale

F = Fraction
SEEDS = range(300)
SIXTEENTHS = [F(k, 4) for k in range(32)]  # a note on every 16th of two bars
F_SHARP_MINOR = Key.parse("F# minor")


def walks(key: Key, **settings: float) -> list[list[int]]:
    """Walks over the octave from the key's tonic in octave 3, one per seed."""
    chosen = MotifSettings(**settings)  # type: ignore[arg-type]  # each one is a number
    return [walk(Random(seed), key, SIXTEENTHS, chosen) for seed in SEEDS]


def moves(key: Key, path: list[int]) -> list[int]:
    """Each move of a walk, in notes of the key: 1 is a step up, -2 a leap down."""
    low = key.pitch(0, 3)
    notes = key.pitches(low, low + 12)
    return [notes.index(b) - notes.index(a) for a, b in pairwise(path)]


@pytest.mark.parametrize(
    ("key", "tonic_third_fifth"),
    [
        ("C major", {0, 4, 7}),
        ("A minor", {9, 0, 4}),
        ("D dorian", {2, 5, 9}),
        ("E phrygian", {4, 7, 11}),
        ("D harmonic minor", {2, 5, 9}),
        ("C major pentatonic", {0, 4, 7}),
        ("A minor pentatonic", {9, 0, 4}),
        ("A blues", {9, 0, 4}),
    ],
)
def test_stable_pitch_classes_are_the_tonic_third_and_fifth(
    key: str, tonic_third_fifth: set[int]
) -> None:
    assert stable_pitch_classes(Key.parse(key)) == tonic_third_fifth


@pytest.mark.parametrize(
    ("key", "chord"),
    [
        ("C major", {0, 4, 7, 11}),
        ("A minor", {9, 0, 4, 7}),
        ("D dorian", {2, 5, 9, 0}),
        ("D harmonic minor", {2, 5, 9, 1}),
        ("A minor pentatonic", {9, 0, 4, 7}),
        ("C major pentatonic", {0, 4, 7}),  # no seventh in the scale
    ],
)
def test_chord_pitch_classes_add_the_seventh(key: str, chord: set[int]) -> None:
    assert chord_pitch_classes(Key.parse(key)) == chord


@pytest.mark.parametrize("scale", SCALES, ids=lambda scale: scale.name)
def test_every_pitch_is_in_the_key_and_the_range(scale: Scale) -> None:
    key = Key("Bb", scale)
    low = key.pitch(0, 3)
    for path in walks(key, leaps=0.4, arpeggio=0.3):
        assert len(path) == len(SIXTEENTHS)
        assert all(pitch in key and low <= pitch <= low + 12 for pitch in path)


def test_a_leap_is_followed_by_a_step_back() -> None:
    leaps_seen = 0
    for path in walks(F_SHARP_MINOR, leaps=0.6, repeats=0.1):
        for move, after in pairwise(moves(F_SHARP_MINOR, path)):
            if abs(move) > 1:
                leaps_seen += 1
                assert after == (-1 if move > 0 else 1)
    assert leaps_seen > 1000


@pytest.mark.parametrize("largest", [3, 7, 12])
def test_leaps_go_as_wide_as_the_largest_leap_and_no_wider(largest: int) -> None:
    paths = walks(F_SHARP_MINOR, leaps=0.8, repeats=0, largest_leap=largest)

    assert max(abs(b - a) for path in paths for a, b in pairwise(path)) == largest


def test_steps_are_likelier_than_leaps_and_repeats_happen() -> None:
    every_move = [m for path in walks(F_SHARP_MINOR) for m in moves(F_SHARP_MINOR, path)]
    steps = sum(abs(m) == 1 for m in every_move)
    leaps = sum(abs(m) > 1 for m in every_move)
    repeats = sum(m == 0 for m in every_move)

    assert steps > 2 * leaps
    assert repeats > 0.1 * len(every_move)


def test_without_leaps_or_repeats_every_move_is_a_step() -> None:
    for path in walks(F_SHARP_MINOR, leaps=0, repeats=0):
        assert {abs(m) for m in moves(F_SHARP_MINOR, path)} == {1}


def test_with_only_repeats_the_walk_stays_on_its_first_note() -> None:
    for path in walks(F_SHARP_MINOR, leaps=0, repeats=1):
        assert len(set(path)) == 1


def test_an_arpeggio_moves_between_chord_tones_a_third_or_more_apart() -> None:
    chord = chord_pitch_classes(F_SHARP_MINOR)
    for path in walks(F_SHARP_MINOR, leaps=0, repeats=0, arpeggio=1):
        assert all(pitch % 12 in chord for pitch in path[1:])
        assert all(abs(b - a) >= 3 for a, b in pairwise(path))


def turn_rate() -> float:
    """How often a run of arpeggios over two octaves turns round."""
    turns = [
        (a > 0) != (b > 0)
        for path in walks(F_SHARP_MINOR, leaps=0, repeats=0, arpeggio=1, span=24)
        for a, b in pairwise(b - a for a, b in pairwise(path))
    ]
    return sum(turns) / len(turns)


def test_an_arpeggio_tends_to_carry_on_the_way_it_was_going(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    carrying_on = turn_rate()
    monkeypatch.setattr(pitch, "ARPEGGIO_RUN", 1)

    assert carrying_on < turn_rate() - 0.15  # about 0.38 against 0.59


def test_an_arpeggio_is_not_a_leap_to_step_back_from() -> None:
    steps_back = [
        (a, b)
        for path in walks(F_SHARP_MINOR, leaps=0, repeats=0, arpeggio=1)
        for a, b in pairwise(moves(F_SHARP_MINOR, path))
        if abs(a) > 1 and b == (-1 if a > 0 else 1)
    ]

    assert not steps_back


def stable_share(key: Key, *, strong: bool) -> float:
    stable = stable_pitch_classes(key)
    notes = [
        pitch
        for path in walks(key)
        for start, pitch in zip(SIXTEENTHS, path, strict=True)
        if is_strong_beat(start) == strong
    ]
    return sum(pitch % 12 in stable for pitch in notes) / len(notes)


@pytest.mark.parametrize("key", ["F# minor", "C phrygian", "Eb minor pentatonic"])
def test_beats_1_and_3_favour_the_tonic_third_and_fifth(key: str) -> None:
    parsed = Key.parse(key)

    assert stable_share(parsed, strong=True) > stable_share(parsed, strong=False) + 0.15


def test_the_walk_steps_when_no_move_with_a_chance_fits() -> None:
    # From C3, the bottom of the range, the nearest leap is E3: wider than a minor third.
    settings = MotifSettings(span=7, leaps=1, repeats=0, largest_leap=3)
    from_c = [
        b
        for seed in SEEDS
        for a, b in pairwise(walk(Random(seed), Key.parse("C major"), SIXTEENTHS, settings))
        if a == 60
    ]

    assert from_c
    assert set(from_c) == {62}


def test_a_walk_can_carry_on_from_a_note() -> None:
    settings = MotifSettings(leaps=0, repeats=0)
    firsts = {
        walk(Random(seed), F_SHARP_MINOR, SIXTEENTHS[:4], settings, after=69)[0] for seed in SEEDS
    }

    assert firsts == {68, 71}  # a step either way from A3: G#3 or B3


@pytest.mark.parametrize("after", [61, 70, 90])  # below the range, not in the key, above it
def test_a_walk_carries_on_only_from_a_note_in_its_range(after: int) -> None:
    with pytest.raises(ValueError, match="carry on from a note of F# minor from 66 to 78"):
        walk(Random(1), F_SHARP_MINOR, SIXTEENTHS, MotifSettings(), after=after)


# Following chords

D_MAJOR = frozenset({2, 6, 9})  # VI of F# minor
A_MAJOR = frozenset({9, 1, 4})  # III
D_THEN_A = [D_MAJOR] * 16 + [A_MAJOR] * 16  # a bar of each, under SIXTEENTHS


def chord_share(*, strong: bool) -> float:
    notes = [
        pitch % 12 in chord
        for seed in SEEDS
        for start, pitch, chord in zip(
            SIXTEENTHS,
            walk(Random(seed), F_SHARP_MINOR, SIXTEENTHS, MotifSettings(), harmony=D_THEN_A),
            D_THEN_A,
            strict=True,
        )
        if is_strong_beat(start) == strong
    ]
    return sum(notes) / len(notes)


def test_with_harmony_beats_1_and_3_favour_the_chords_notes() -> None:
    assert chord_share(strong=True) > chord_share(strong=False) + 0.15


def test_with_harmony_an_arpeggio_moves_between_the_notes_of_each_chord() -> None:
    settings = MotifSettings(leaps=0, repeats=0, arpeggio=1)
    for seed in SEEDS:
        path = walk(Random(seed), F_SHARP_MINOR, SIXTEENTHS, settings, harmony=D_THEN_A)
        after_the_first = list(zip(path, D_THEN_A, strict=True))[1:]

        assert all(pitch % 12 in chord for pitch, chord in after_the_first)


@pytest.mark.parametrize("chords", [0, 31, 33])
def test_harmony_needs_a_chord_for_each_start(chords: int) -> None:
    with pytest.raises(ValueError, match="harmony needs a chord for each of 32 starts"):
        walk(Random(1), F_SHARP_MINOR, SIXTEENTHS, MotifSettings(), harmony=[D_MAJOR] * chords)
