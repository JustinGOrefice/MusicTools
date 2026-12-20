import math
from fractions import Fraction
from itertools import pairwise
from statistics import mean

import pytest

from musictools.melody import Grid, MotifSettings, generate_motif
from musictools.melody.motif import (
    OFF_BEAT_VELOCITY,
    ON_BEAT_VELOCITY,
    STRONG_VELOCITY,
    VELOCITY_SPREAD,
)
from musictools.midi import Clip, midi_bytes
from musictools.theory import SCALES, Key

F = Fraction
SEEDS = range(300)
F_SHARP_MINOR = Key.parse("F# minor")
KEYS = [Key(tonic, scale) for tonic in ("F#", "Bb") for scale in SCALES]

SETTINGS = {
    "default": MotifSettings(),
    "triplets": MotifSettings(bars=2, grid=Grid.TRIPLET, syncopation=0.7),
    "busy and leaping": MotifSettings(density=0.9, leaps=0.6, repeats=0.1, span=7),
    "sparse and wide": MotifSettings(bars=2, density=0.1, octave=5, span=24, staccato=1),
}


def motifs(key: Key, settings: MotifSettings) -> list[Clip]:
    return [generate_motif(key, seed, settings) for seed in SEEDS]


@pytest.mark.parametrize("settings", SETTINGS.values(), ids=SETTINGS.keys())
@pytest.mark.parametrize("key", KEYS, ids=str)
def test_every_note_is_in_the_key_and_the_range(key: Key, settings: MotifSettings) -> None:
    low, high = settings.pitch_range(key)
    for clip in motifs(key, settings):
        assert all(note.pitch in key and low <= note.pitch <= high for note in clip.notes)


@pytest.mark.parametrize("settings", SETTINGS.values(), ids=SETTINGS.keys())
def test_no_motif_is_empty_overlaps_or_overruns(settings: MotifSettings) -> None:
    for clip in motifs(F_SHARP_MINOR, settings):
        assert clip.notes
        assert all(a.end <= b.start for a, b in pairwise(clip.notes))  # one note at a time
        assert all(0 <= note.start < note.end <= clip.length for note in clip.notes)


def test_the_lowest_density_still_gives_a_note() -> None:
    settings = MotifSettings(density=1e-9)

    assert {len(clip.notes) for clip in motifs(F_SHARP_MINOR, settings)} == {1}


@pytest.mark.parametrize("settings", SETTINGS.values(), ids=SETTINGS.keys())
def test_the_same_seed_gives_the_same_motif(settings: MotifSettings) -> None:
    for seed in range(50):
        first = generate_motif(F_SHARP_MINOR, seed, settings)
        again = generate_motif(F_SHARP_MINOR, seed, settings)

        assert first == again
        assert midi_bytes(first) == midi_bytes(again)


def test_different_seeds_give_different_motifs() -> None:
    assert len({generate_motif(F_SHARP_MINOR, seed).notes for seed in SEEDS}) == len(SEEDS)


def test_more_density_gives_more_notes() -> None:
    counts = [
        mean(len(clip.notes) for clip in motifs(F_SHARP_MINOR, MotifSettings(density=density)))
        for density in (0.2, 0.4, 0.6, 0.8)
    ]

    assert counts == sorted(counts)
    assert counts[-1] - counts[0] > 8  # 0.6 of 16 steps is about 10 notes more


def test_more_syncopation_puts_more_notes_off_the_beat() -> None:
    def off_the_beat(syncopation: float) -> float:
        settings = MotifSettings(syncopation=syncopation)
        starts = [n.start for clip in motifs(F_SHARP_MINOR, settings) for n in clip.notes]
        return sum(start.denominator != 1 for start in starts) / len(starts)

    shares = [off_the_beat(syncopation) for syncopation in (0, 0.25, 0.5, 0.75, 1)]

    assert shares == sorted(shares)
    assert shares[-1] - shares[0] > 0.2


def test_strong_beats_are_a_little_louder() -> None:
    notes = [note for clip in motifs(F_SHARP_MINOR, MotifSettings()) for note in clip.notes]
    levels = {
        STRONG_VELOCITY: [n.velocity for n in notes if n.start % 2 == 0],
        ON_BEAT_VELOCITY: [n.velocity for n in notes if n.start % 2 == 1],
        OFF_BEAT_VELOCITY: [n.velocity for n in notes if n.start.denominator != 1],
    }

    for level, velocities in levels.items():
        assert all(abs(velocity - level) <= VELOCITY_SPREAD for velocity in velocities)
        assert mean(velocities) == pytest.approx(level, abs=1)


@pytest.mark.parametrize("bars", [1, 2])
@pytest.mark.parametrize("grid", list(Grid))
def test_a_motif_is_a_4_4_clip_on_its_grid(bars: int, grid: Grid) -> None:
    clip = generate_motif(F_SHARP_MINOR, 7, MotifSettings(bars=bars, grid=grid))

    assert clip.length == 4 * bars
    assert clip.time_signature == (4, 4)
    assert all((note.start / grid.step).denominator == 1 for note in clip.notes)
    assert midi_bytes(clip).startswith(b"MThd")


def test_the_range_starts_at_the_tonic_in_the_octave() -> None:
    assert MotifSettings().pitch_range(F_SHARP_MINOR) == (66, 78)  # F#3 to F#4
    assert MotifSettings(octave=1, span=7).pitch_range(Key.parse("C major")) == (36, 43)


@pytest.mark.parametrize(("octave", "message"), [(8, "past the top of the MIDI range"),
                                                  (-3, "outside the MIDI range")])  # fmt: skip
def test_a_range_outside_midi_is_refused(octave: int, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        generate_motif(F_SHARP_MINOR, 1, MotifSettings(octave=octave))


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
        ({"repeats": None}, TypeError, "repeats must be a number"),
        ({"leaps": 0.6, "repeats": 0.6}, ValueError, "add up to at most 1, not 1.2"),
        ({"staccato": 2}, ValueError, "staccato must be from 0 to 1"),
    ],
)
def test_bad_settings_are_refused(
    changes: dict[str, object], error: type[Exception], message: str
) -> None:
    with pytest.raises(error, match=message):
        MotifSettings(**changes)  # type: ignore[arg-type]  (deliberately wrong types)


def test_settings_take_fractions_and_ints() -> None:
    settings = MotifSettings(density=F(1, 2), syncopation=1, leaps=0, repeats=F(1, 3))

    assert generate_motif(F_SHARP_MINOR, 1, settings).notes


@pytest.mark.parametrize(
    ("key", "seed", "error", "message"),
    [
        ("F# minor", 1, TypeError, "key must be a Key"),
        (F_SHARP_MINOR, 1.0, TypeError, "seed must be an int"),
        (F_SHARP_MINOR, True, TypeError, "seed must be an int"),
    ],
)
def test_bad_arguments_are_refused(
    key: object, seed: object, error: type[Exception], message: str
) -> None:
    with pytest.raises(error, match=message):
        generate_motif(key, seed)  # type: ignore[arg-type]  (deliberately wrong types)
