"""Melodies for hip hop beats: motifs in a key, built into phrases in a style's manner."""

from musictools.melody.motif import generate_motif
from musictools.melody.phrase import PHRASE_BARS, Form, generate_phrase, home_pitch_classes
from musictools.melody.pitch import chord_pitch_classes, stable_pitch_classes, walk
from musictools.melody.rhythm import BEATS_PER_BAR, Grid, note_lengths, onsets
from musictools.melody.settings import MotifSettings
from musictools.melody.styles import MELODY_STYLES, Melody, MelodyStyle, generate_melody

__all__ = [
    "BEATS_PER_BAR",
    "MELODY_STYLES",
    "PHRASE_BARS",
    "Form",
    "Grid",
    "Melody",
    "MelodyStyle",
    "MotifSettings",
    "chord_pitch_classes",
    "generate_melody",
    "generate_motif",
    "generate_phrase",
    "home_pitch_classes",
    "note_lengths",
    "onsets",
    "stable_pitch_classes",
    "walk",
]
