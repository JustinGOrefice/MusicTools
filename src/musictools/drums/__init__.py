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
from musictools.drums.presets import PRESETS, Preset, Style, get_preset, presets_for

__all__ = [
    "ACCENT",
    "BEATS_PER_BAR",
    "GENERAL_MIDI",
    "GHOST",
    "GRIDS",
    "HIT_LENGTH",
    "NORMAL",
    "PRESETS",
    "DrumMap",
    "DrumPattern",
    "Hit",
    "Instrument",
    "Preset",
    "Style",
    "format_pattern",
    "get_preset",
    "load_drum_map",
    "parse_pattern",
    "presets_for",
    "repeat",
    "to_clip",
]
