"""Drum patterns for hip hop beats, written in step notation and played on a drum kit."""

from musictools.drums.clip import HIT_LENGTH, to_clip
from musictools.drums.drum_map import GENERAL_MIDI, DrumMap, load_drum_map
from musictools.drums.notation import GRIDS, format_pattern, parse_pattern
from musictools.drums.pattern import (
    ACCENT,
    BEATS_PER_BAR,
    GHOST,
    NORMAL,
    DrumPattern,
    Hit,
    Instrument,
    repeat,
)

__all__ = [
    "ACCENT",
    "BEATS_PER_BAR",
    "GENERAL_MIDI",
    "GHOST",
    "GRIDS",
    "HIT_LENGTH",
    "NORMAL",
    "DrumMap",
    "DrumPattern",
    "Hit",
    "Instrument",
    "format_pattern",
    "load_drum_map",
    "parse_pattern",
    "repeat",
    "to_clip",
]
