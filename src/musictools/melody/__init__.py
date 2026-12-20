"""Melodies for hip hop beats: short motifs in a key, built from a seed."""

from musictools.melody.motif import MotifSettings, generate_motif
from musictools.melody.pitch import stable_pitch_classes, walk
from musictools.melody.rhythm import BEATS_PER_BAR, Grid, note_lengths, onsets

__all__ = [
    "BEATS_PER_BAR",
    "Grid",
    "MotifSettings",
    "generate_motif",
    "note_lengths",
    "onsets",
    "stable_pitch_classes",
    "walk",
]
