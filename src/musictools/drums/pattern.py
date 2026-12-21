"""Drum patterns: which drums play, where in the bar, and how hard."""

import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from fractions import Fraction
from itertools import pairwise

from musictools.midi import Beats

BEATS_PER_BAR = 4
"""Patterns are in 4/4."""

GHOST = 50
NORMAL = 100
ACCENT = 127
"""Velocities for a ghost note, an ordinary hit and an accent."""


class Instrument(StrEnum):
    """A drum a pattern can play. Its value is its name in step notation and drum maps."""

    KICK = "kick"
    SNARE = "snare"
    CLAP = "clap"
    RIM = "rim"
    CLOSED_HAT = "hat"
    OPEN_HAT = "open-hat"
    PERC = "perc"
    CRASH = "crash"
    LOW_TOM = "low-tom"
    MID_TOM = "mid-tom"
    HIGH_TOM = "high-tom"
    TAMBOURINE = "tambourine"
    COWBELL = "cowbell"
    SHAKER = "shaker"

    @classmethod
    def named(cls, name: str) -> Instrument:
        """The instrument with this name, such as "kick" or "open-hat", in any case."""
        try:
            return cls(name.strip().lower())
        except ValueError:
            choices = ", ".join(instrument.value for instrument in cls)
            raise ValueError(f"unknown instrument {name!r}; choose one of: {choices}") from None


def _whole(value: int, what: str, low: int, high: int | None = None) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{what} must be an int, not {value!r}")
    if value < low or (high is not None and value > high):
        limits = f"from {low} to {high}" if high is not None else f"at least {low}"
        raise ValueError(f"{what} must be {limits}, not {value}")
    return value


@dataclass(frozen=True, slots=True, init=False)
class Hit:
    """One drum hit: where it falls, in beats from the start of the pattern, and how hard."""

    position: Fraction
    velocity: int

    def __init__(self, position: Beats, velocity: int = NORMAL) -> None:
        if isinstance(position, bool) or not isinstance(position, int | Fraction):
            raise TypeError(
                f"position must be an int or a Fraction of a beat, not {position!r} "
                "(floats are refused so timings stay exact)"
            )
        if position < 0:
            raise ValueError(f"position must not be negative, not {position}")
        object.__setattr__(self, "position", Fraction(position))
        object.__setattr__(self, "velocity", _whole(velocity, "velocity", 1, 127))


@dataclass(frozen=True, slots=True, init=False)
class DrumPattern:
    """A whole number of bars of 4/4, and the hits each instrument plays in them.

    `tracks` keeps the instruments in the order they were given, each with its hits in
    time order. An instrument may have no hits, so a row of rests survives a round trip.
    """

    bars: int
    tracks: tuple[tuple[Instrument, tuple[Hit, ...]], ...]

    def __init__(self, bars: int, tracks: Mapping[Instrument, Iterable[Hit]]) -> None:
        _whole(bars, "bars", 1)
        length = bars * BEATS_PER_BAR
        checked = []
        for instrument, hits in tracks.items():
            if not isinstance(instrument, Instrument):
                raise TypeError(f"tracks must be keyed by Instrument, not {instrument!r}")
            ordered = tuple(sorted(hits, key=_position))
            for hit in ordered:
                if hit.position >= length:
                    raise ValueError(
                        f"{instrument} hit at beat {hit.position} is past the end of "
                        f"a {bars}-bar pattern"
                    )
            for first, second in pairwise(ordered):
                if first.position == second.position:
                    raise ValueError(f"two {instrument} hits at beat {first.position}")
            checked.append((instrument, ordered))
        object.__setattr__(self, "bars", bars)
        object.__setattr__(self, "tracks", tuple(checked))

    @property
    def length(self) -> Fraction:
        """The pattern's length in beats."""
        return Fraction(self.bars * BEATS_PER_BAR)

    @property
    def instruments(self) -> tuple[Instrument, ...]:
        return tuple(instrument for instrument, _ in self.tracks)

    def hits(self, instrument: Instrument) -> tuple[Hit, ...]:
        """The hits one instrument plays, in time order; none if it is not in the pattern."""
        return dict(self.tracks).get(instrument, ())


def _position(hit: Hit) -> Fraction:
    if not isinstance(hit, Hit):
        raise TypeError(f"hits must be Hit values, not {hit!r}")
    return hit.position


def repeat(pattern: DrumPattern, bars: int) -> DrumPattern:
    """Loop a pattern from its start until it is `bars` long, cutting the last loop short."""
    _whole(bars, "bars", 1)
    end = bars * BEATS_PER_BAR
    loops = math.ceil(bars / pattern.bars)
    tracks = {
        instrument: [
            Hit(hit.position + loop * pattern.length, hit.velocity)
            for loop in range(loops)
            for hit in hits
            if hit.position + loop * pattern.length < end
        ]
        for instrument, hits in pattern.tracks
    }
    return DrumPattern(bars, tracks)
