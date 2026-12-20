from fractions import Fraction
from itertools import pairwise
from random import Random

import pytest

from musictools.melody import stable_pitch_classes, walk
from musictools.melody.pitch import LARGEST_LEAP
from musictools.melody.rhythm import is_strong_beat
from musictools.theory import SCALES, Key, Scale

F = Fraction
SEEDS = range(300)
SIXTEENTHS = [F(k, 4) for k in range(32)]  # a note on every 16th of two bars
F_SHARP_MINOR = Key.parse("F# minor")


def walks(key: Key, *, leaps: float = 0.2, repeats: float = 0.2) -> list[list[int]]:
    """Walks over the octave from the key's tonic in octave 3, one per seed."""
    low = key.pitch(0, 3)
    return [
        walk(Random(seed), key, SIXTEENTHS, low, low + 12, leaps=leaps, repeats=repeats)
        for seed in SEEDS
    ]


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


@pytest.mark.parametrize("scale", SCALES, ids=lambda scale: scale.name)
def test_every_pitch_is_in_the_key_and_the_range(scale: Scale) -> None:
    key = Key("Bb", scale)
    low = key.pitch(0, 3)
    for path in walks(key, leaps=0.4):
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


def test_leaps_are_at_most_a_fifth() -> None:
    for path in walks(F_SHARP_MINOR, leaps=0.8, repeats=0):
        assert all(abs(b - a) <= LARGEST_LEAP for a, b in pairwise(path))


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


def test_the_walk_steps_when_no_leap_fits() -> None:
    key = Key.parse("C major")

    path = walk(Random(1), key, SIXTEENTHS[:8], 60, 62, leaps=1, repeats=0)

    assert all(abs(b - a) == 2 for a, b in pairwise(path))  # C and D in turn


@pytest.mark.parametrize(("low", "high"), [(60, 60), (61, 61), (61, 63)])
def test_the_walk_needs_two_notes_to_move_between(low: int, high: int) -> None:
    with pytest.raises(ValueError, match="fewer than 2 notes of C major"):
        walk(Random(1), Key.parse("C major"), SIXTEENTHS, low, high, leaps=0.2, repeats=0.2)
