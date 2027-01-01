"""Melodies for hip hop beats: motifs in a key, built into phrases in a style's manner."""

from musictools.melody.harmony import (
    chord_homes,
    chord_tones,
    chords_by_bar,
    fit_to_chords,
    progression_in_key,
    strong_beats,
)
from musictools.melody.motif import generate_motif
from musictools.melody.phrase import PHRASE_BARS, Form, generate_phrase, home_pitch_classes
from musictools.melody.pitch import chord_pitch_classes, stable_pitch_classes, walk
from musictools.melody.rhythm import Grid, note_lengths, onsets
from musictools.melody.settings import MotifSettings
from musictools.melody.styles import (
    MELODY_STYLE_NAMES,
    MELODY_STYLES,
    Melody,
    MelodyStyle,
    generate_melody,
)
from musictools.midi import BEATS_PER_BAR

__all__ = [
    "BEATS_PER_BAR",
    "MELODY_STYLES",
    "MELODY_STYLE_NAMES",
    "PHRASE_BARS",
    "Form",
    "Grid",
    "Melody",
    "MelodyStyle",
    "MotifSettings",
    "chord_homes",
    "chord_pitch_classes",
    "chord_tones",
    "chords_by_bar",
    "fit_to_chords",
    "generate_melody",
    "generate_motif",
    "generate_phrase",
    "home_pitch_classes",
    "note_lengths",
    "onsets",
    "progression_in_key",
    "stable_pitch_classes",
    "strong_beats",
    "walk",
]
