"""Drum patterns for hip hop beats, written in step notation and played on a drum kit."""

from musictools.drums.clip import HIT_LENGTH, to_clip
from musictools.drums.drum_map import GENERAL_MIDI, PADS, DrumMap, load_drum_map
from musictools.drums.feel import (
    STYLE_FEELS,
    Feel,
    apply_feel,
    dynamics,
    extend,
    fill,
    nudge,
    play_preset,
    rolls,
    swing,
)
from musictools.drums.notation import GRIDS, format_pattern, parse_pattern
from musictools.drums.pattern import (
    ACCENT,
    GHOST,
    NORMAL,
    DrumPattern,
    Hit,
    Instrument,
    repeat,
)
from musictools.drums.presets import (
    PRESETS,
    Preset,
    Style,
    get_preset,
    pick_preset,
    presets_for,
)
from musictools.midi import BEATS_PER_BAR

__all__ = [
    "ACCENT",
    "BEATS_PER_BAR",
    "GENERAL_MIDI",
    "GHOST",
    "GRIDS",
    "HIT_LENGTH",
    "NORMAL",
    "PADS",
    "PRESETS",
    "STYLE_FEELS",
    "DrumMap",
    "DrumPattern",
    "Feel",
    "Hit",
    "Instrument",
    "Preset",
    "Style",
    "apply_feel",
    "dynamics",
    "extend",
    "fill",
    "format_pattern",
    "get_preset",
    "load_drum_map",
    "nudge",
    "parse_pattern",
    "pick_preset",
    "play_preset",
    "presets_for",
    "repeat",
    "rolls",
    "swing",
    "to_clip",
]
