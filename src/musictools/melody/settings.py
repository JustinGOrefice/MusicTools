"""The settings a motif is made with, shared by the rhythm, the pitch walk and the phrases."""

import math
import numbers
from dataclasses import dataclass

from musictools.melody.rhythm import Grid
from musictools.theory import HIGHEST_PITCH, Key, pitch_name

_BARS = (1, 2)
_SPANS = range(7, 25)  # a fifth to two octaves
_LEAPS = range(3, 13)  # a minor third to an octave


def check_int(value: int, what: str) -> int:
    """Refuse anything but an int, bools included, naming the setting."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{what} must be an int, not {value!r}")
    return value


def check_share(value: float, what: str, *, zero: bool = True) -> None:
    """Check that a setting is a number from 0 to 1, or above 0 when `zero` is false."""
    if isinstance(value, bool) or not isinstance(value, numbers.Real):
        raise TypeError(f"{what} must be a number from 0 to 1, not {value!r}")
    if not math.isfinite(value) or not 0 <= value <= 1 or (value == 0 and not zero):
        limits = "from 0 to 1" if zero else "more than 0 and at most 1"
        raise ValueError(f"{what} must be {limits}, not {value}")


def _check_within(value: int, what: str, allowed: range) -> None:
    if check_int(value, what) not in allowed:
        raise ValueError(f"{what} must be from {allowed[0]} to {allowed[-1]}, not {value}")


@dataclass(frozen=True, slots=True)
class MotifSettings:
    """How a motif is made.

    - `bars`: 1 or 2.
    - `grid`: the grid notes start on: 16ths, 8th-note triplets, 8ths or quarter-note
      triplets.
    - `density`: the share of grid steps that start a note, more than 0 and at most 1.
    - `syncopation`: 0 favours the beats, 0.5 favours nothing, 1 favours the steps between.
    - `octave`: where the range starts: the key's tonic in this octave, counted as in
      Ableton Live, where middle C is C3.
    - `span`: how far the range reaches above that tonic, in semitones, 7 to 24.
    - `leaps`, `repeats` and `arpeggio`: the chance that a move from one note to the next
      leaps, repeats the note, or moves to the next chord tone (the tonic, third, fifth or
      seventh) up or down. Otherwise it steps to the next scale note up or down. Together
      they are at most 1.
    - `largest_leap`: the widest leap, in semitones, from 3 (a minor third) to 12 (an
      octave). A leap is two or more scale notes.
    - `staccato`: the chance that a note is cut short, leaving a rest before the next,
      rather than held until it.
    - `legato`: whether, in a phrase, a note held to the end of its section carries on
      over into the next section until the next note starts, as a lead played legato
      does, rather than stopping at the section's end. Over chords, it carries on only
      if the chords it would then sound over on beats 1 and 3 share a note.
    - `ostinato`: whether each bar of a two-bar motif plays the same rhythm, as a riff
      does. The second bar has the first's note starts and lengths, and its pitches walk
      on from the first bar's, so it answers the first in its rhythm. The first bar's last
      note ends by the bar line. A one-bar motif is the same either way.
    """

    bars: int = 1
    grid: Grid = Grid.SIXTEENTH
    density: float = 0.4
    syncopation: float = 0.3
    octave: int = 3
    span: int = 12
    leaps: float = 0.2
    largest_leap: int = 7
    repeats: float = 0.2
    arpeggio: float = 0.0
    staccato: float = 0.3
    legato: bool = False
    ostinato: bool = False

    def __post_init__(self) -> None:
        if check_int(self.bars, "bars") not in _BARS:
            raise ValueError(f"bars must be 1 or 2, not {self.bars}")
        if not isinstance(self.grid, Grid):
            raise TypeError(f"grid must be a Grid, such as Grid.TRIPLET, not {self.grid!r}")
        check_share(self.density, "density", zero=False)
        check_share(self.syncopation, "syncopation")
        check_int(self.octave, "octave")
        _check_within(self.span, "span", _SPANS)
        check_share(self.leaps, "leaps")
        _check_within(self.largest_leap, "largest_leap", _LEAPS)
        check_share(self.repeats, "repeats")
        check_share(self.arpeggio, "arpeggio")
        moves = self.leaps + self.repeats + self.arpeggio
        if moves > 1:
            raise ValueError(f"leaps, repeats and arpeggio must add up to at most 1, not {moves}")
        check_share(self.staccato, "staccato")
        if not isinstance(self.legato, bool):
            raise TypeError(f"legato must be True or False, not {self.legato!r}")
        if not isinstance(self.ostinato, bool):
            raise TypeError(f"ostinato must be True or False, not {self.ostinato!r}")

    def pitch_range(self, key: Key) -> tuple[int, int]:
        """The lowest and highest pitch a motif in `key` may use: the tonic in `octave`,
        and `span` semitones above it."""
        try:
            low = key.pitch(0, self.octave)
        except ValueError:
            raise ValueError(
                f"{key.tonic} in octave {self.octave} is outside the MIDI range, C-2 to G8; "
                "choose another octave"
            ) from None
        high = low + self.span
        if high > HIGHEST_PITCH:
            raise ValueError(
                f"a range of {self.span} semitones from {pitch_name(low)} goes past the top "
                f"of the MIDI range; choose a lower octave"
            )
        return low, high
