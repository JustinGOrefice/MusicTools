"""Motifs: the short idea, a bar or two long, that a melody is built from."""

import random
from collections.abc import Callable
from fractions import Fraction

from musictools.checks import check_int
from musictools.feel import vary_velocity
from musictools.melody.pitch import walk
from musictools.melody.rhythm import is_strong_beat, note_lengths, onsets
from musictools.melody.settings import MotifSettings
from musictools.midi import BEATS_PER_BAR, Clip, Note
from musictools.theory import Key

STRONG_VELOCITY = 100
ON_BEAT_VELOCITY = 92
OFF_BEAT_VELOCITY = 84
"""Velocities on beats 1 and 3, on beats 2 and 4, and off the beat, before variation."""

VELOCITY_SPREAD = 6
"""How far each velocity varies at random, either way."""


def beat_velocity(rng: random.Random, start: Fraction) -> int:
    """A note's velocity: its level for where it falls in the bar, varied a little."""
    if is_strong_beat(start):
        level = STRONG_VELOCITY
    elif start.denominator == 1:
        level = ON_BEAT_VELOCITY
    else:
        level = OFF_BEAT_VELOCITY
    return vary_velocity(level, rng, VELOCITY_SPREAD)


def check_key(key: Key) -> Key:
    """Refuse anything but a Key."""
    if not isinstance(key, Key):
        raise TypeError(f"key must be a Key, such as Key.parse('F# minor'), not {key!r}")
    return key


def motif_notes(
    rng: random.Random,
    key: Key,
    settings: MotifSettings,
    harmony: Callable[[Fraction], frozenset[int]] | None = None,
) -> list[Note]:
    """A motif's notes, in time order, drawing every random choice from `rng`.

    `harmony` gives the pitch classes of the chord at a time in the motif, for the walk
    to follow (see `musictools.melody.pitch.walk`).

    With `settings.ostinato`, the rhythm is drawn for one bar and played in each bar, so
    a one-bar motif comes out the same with it or without.
    """
    drawn = 1 if settings.ostinato else settings.bars
    length = Fraction(drawn * BEATS_PER_BAR)
    s = settings
    rhythm = onsets(rng, drawn, s.grid, s.density, s.syncopation, starts_on=s.starts_on)
    held = note_lengths(rng, rhythm, length, s.grid, s.staccato)
    plays = settings.bars // drawn  # how many times the drawn rhythm plays
    starts = [play * length + start for play in range(plays) for start in rhythm]
    lengths = held * plays
    chords = None if harmony is None else [harmony(start) for start in starts]
    pitches = walk(rng, key, starts, settings, harmony=chords)
    return [
        Note(pitch, start, duration, beat_velocity(rng, start))
        for pitch, start, duration in zip(pitches, starts, lengths, strict=True)
    ]


def generate_motif(key: Key, seed: int, settings: MotifSettings | None = None) -> Clip:
    """A one or two bar motif in `key`, one note at a time, as a clip in 4/4.

    The rhythm comes first: note starts on the grid, chosen by density and syncopation,
    and how long each note lasts, the same in both bars with ostinato settings. Then a
    weighted walk over the key's notes gives each note its pitch (see
    `musictools.melody.pitch.walk`), and each note gets a velocity, a little louder on the
    beat. The seed decides every random choice, so the same key, seed and settings always
    give the same motif.
    """
    check_key(key)
    check_int(seed, "seed")
    if settings is None:
        settings = MotifSettings()
    notes = motif_notes(random.Random(seed), key, settings)
    return Clip(notes, settings.bars * BEATS_PER_BAR, time_signature=(BEATS_PER_BAR, 4))
