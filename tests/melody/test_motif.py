from dataclasses import replace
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
    "half-time triplets": MotifSettings(grid=Grid.QUARTER_TRIPLET, density=0.8, staccato=0.6),
    "8ths": MotifSettings(bars=2, grid=Grid.EIGHTH, repeats=0.5),
    "busy and leaping": MotifSettings(density=0.9, leaps=0.6, repeats=0.1, span=7),
    "sparse and wide": MotifSettings(bars=2, density=0.1, octave=5, span=24, staccato=1),
    "riff": MotifSettings(bars=2, density=0.25, repeats=0.45, staccato=0.5, ostinato=True),
    "with the kicks": MotifSettings(
        bars=2, staccato=0.8, starts_on=(0, F(1, 2), 1, F(3, 2), 2, F(11, 4))
    ),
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


def test_notes_start_only_at_the_times_named_in_every_bar() -> None:
    settings = SETTINGS["with the kicks"]
    starts = [note.start for clip in motifs(F_SHARP_MINOR, settings) for note in clip.notes]

    assert {start % 4 for start in starts} <= set(settings.starts_on)
    assert max(starts) >= 4  # the second bar too


def test_the_lowest_density_still_gives_two_notes() -> None:
    settings = MotifSettings(density=1e-9)

    assert {len(clip.notes) for clip in motifs(F_SHARP_MINOR, settings)} == {2}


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


def bar_rhythms(clip: Clip) -> list[list[tuple[Fraction, Fraction]]]:
    """The starts and lengths of the notes that start in each bar, timed from the bar."""
    bars: list[list[tuple[Fraction, Fraction]]] = [[] for _ in range(clip.length // 4)]
    for note in clip.notes:
        bar = note.start // 4
        bars[bar].append((note.start - 4 * bar, note.duration))
    return bars


@pytest.mark.parametrize("staccato", [0, 0.5, 1])
@pytest.mark.parametrize("grid", list(Grid))
def test_an_ostinato_plays_its_first_bars_rhythm_again_on_other_notes(
    grid: Grid, staccato: float
) -> None:
    settings = MotifSettings(bars=2, grid=grid, staccato=staccato, ostinato=True)
    answered = 0
    for clip in motifs(F_SHARP_MINOR, settings):
        call, answer = bar_rhythms(clip)

        assert answer == call
        assert all(start + length <= 4 for start, length in call)  # stops by the bar line
        pitches = [note.pitch for note in clip.notes]
        answered += pitches[: len(call)] != pitches[len(call) :]
    assert answered > len(SEEDS) / 2  # the walk carries on, so the notes differ


def test_without_ostinato_each_bar_has_its_own_rhythm() -> None:
    clips = motifs(F_SHARP_MINOR, MotifSettings(bars=2, density=0.25))
    alike = [bar_rhythms(clip)[0] == bar_rhythms(clip)[1] for clip in clips]

    assert sum(alike) < len(SEEDS) / 10


@pytest.mark.parametrize("grid", list(Grid))
def test_ostinato_leaves_a_one_bar_motif_as_it_is(grid: Grid) -> None:
    settings = MotifSettings(grid=grid, density=0.25, staccato=0.5)

    assert motifs(F_SHARP_MINOR, replace(settings, ostinato=True)) == motifs(
        F_SHARP_MINOR, settings
    )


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
        generate_motif(key, seed)  # type: ignore[arg-type]  # deliberately wrong types
