"""Motifs: the short idea, a bar or two long, that a melody is built from."""

import math
import numbers
import random
from dataclasses import dataclass
from fractions import Fraction

from musictools.feel import vary_velocity
from musictools.melody.pitch import walk
from musictools.melody.rhythm import BEATS_PER_BAR, Grid, is_strong_beat, note_lengths, onsets
from musictools.midi import Clip, Note
from musictools.theory import HIGHEST_PITCH, Key, pitch_name

STRONG_VELOCITY = 100
ON_BEAT_VELOCITY = 92
OFF_BEAT_VELOCITY = 84
"""Velocities on beats 1 and 3, on beats 2 and 4, and off the beat, before variation."""

VELOCITY_SPREAD = 6
"""How far each velocity varies at random, either way."""

_BARS = (1, 2)
_SPANS = range(7, 25)  # a fifth to two octaves


def _check_int(value: int, what: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{what} must be an int, not {value!r}")
    return value


def _check_share(value: float, what: str, *, zero: bool = True) -> None:
    """Check that a setting is a number from 0 to 1, or above 0 when `zero` is false."""
    if isinstance(value, bool) or not isinstance(value, numbers.Real):
        raise TypeError(f"{what} must be a number from 0 to 1, not {value!r}")
    if not math.isfinite(value) or not 0 <= value <= 1 or (value == 0 and not zero):
        limits = "from 0 to 1" if zero else "more than 0 and at most 1"
        raise ValueError(f"{what} must be {limits}, not {value}")


@dataclass(frozen=True, slots=True)
class MotifSettings:
    """How `generate_motif` makes a motif.

    - `bars`: 1 or 2.
    - `grid`: the grid notes start on, 16ths or 8th-note triplets.
    - `density`: the share of grid steps that start a note, more than 0 and at most 1.
    - `syncopation`: 0 favours the beats, 0.5 favours nothing, 1 favours the steps between.
    - `octave`: where the range starts: the key's tonic in this octave, counted as in
      Ableton Live, where middle C is C3.
    - `span`: how far the range reaches above that tonic, in semitones, 7 to 24.
    - `leaps` and `repeats`: the chance that a move from one note to the next leaps (two
      or more scale notes, up to a fifth) or repeats the note. Otherwise it steps to the
      next scale note up or down. Together they are at most 1.
    - `staccato`: the chance that a note is cut short, leaving a rest before the next,
      rather than held until it.
    """

    bars: int = 1
    grid: Grid = Grid.SIXTEENTH
    density: float = 0.4
    syncopation: float = 0.3
    octave: int = 3
    span: int = 12
    leaps: float = 0.2
    repeats: float = 0.2
    staccato: float = 0.3

    def __post_init__(self) -> None:
        if _check_int(self.bars, "bars") not in _BARS:
            raise ValueError(f"bars must be 1 or 2, not {self.bars}")
        if not isinstance(self.grid, Grid):
            raise TypeError(f"grid must be a Grid, such as Grid.TRIPLET, not {self.grid!r}")
        _check_share(self.density, "density", zero=False)
        _check_share(self.syncopation, "syncopation")
        _check_int(self.octave, "octave")
        if _check_int(self.span, "span") not in _SPANS:
            raise ValueError(f"span must be from {_SPANS[0]} to {_SPANS[-1]}, not {self.span}")
        _check_share(self.leaps, "leaps")
        _check_share(self.repeats, "repeats")
        if self.leaps + self.repeats > 1:
            raise ValueError(
                f"leaps and repeats must add up to at most 1, not {self.leaps + self.repeats}"
            )
        _check_share(self.staccato, "staccato")

    def pitch_range(self, key: Key) -> tuple[int, int]:
        """The lowest and highest pitch a motif in `key` may use: the tonic in `octave`,
        and `span` semitones above it."""
        low = key.pitch(0, self.octave)
        high = low + self.span
        if high > HIGHEST_PITCH:
            raise ValueError(
                f"a range of {self.span} semitones from {pitch_name(low)} goes past the top "
                f"of the MIDI range; choose a lower octave"
            )
        return low, high


def _velocity(rng: random.Random, start: Fraction) -> int:
    if is_strong_beat(start):
        level = STRONG_VELOCITY
    elif start.denominator == 1:
        level = ON_BEAT_VELOCITY
    else:
        level = OFF_BEAT_VELOCITY
    return vary_velocity(level, rng, VELOCITY_SPREAD)


def generate_motif(key: Key, seed: int, settings: MotifSettings | None = None) -> Clip:
    """A one or two bar motif in `key`, one note at a time, as a clip in 4/4.

    The rhythm comes first: note starts on the grid, chosen by density and syncopation,
    and how long each note lasts. Then a weighted walk over the key's notes gives each
    note its pitch (see `musictools.melody.pitch.walk`), and each note gets a velocity, a
    little louder on the beat. The seed decides every random choice, so the same key,
    seed and settings always give the same motif.
    """
    if not isinstance(key, Key):
        raise TypeError(f"key must be a Key, such as Key.parse('F# minor'), not {key!r}")
    _check_int(seed, "seed")
    if settings is None:
        settings = MotifSettings()
    low, high = settings.pitch_range(key)
    rng = random.Random(seed)
    length = Fraction(settings.bars * BEATS_PER_BAR)
    starts = onsets(rng, settings.bars, settings.grid, settings.density, settings.syncopation)
    lengths = note_lengths(rng, starts, length, settings.grid, settings.staccato)
    pitches = walk(rng, key, starts, low, high, leaps=settings.leaps, repeats=settings.repeats)
    notes = [
        Note(pitch, start, duration, _velocity(rng, start))
        for pitch, start, duration in zip(pitches, starts, lengths, strict=True)
    ]
    return Clip(notes, length, time_signature=(BEATS_PER_BAR, 4))
