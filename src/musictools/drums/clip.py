"""Turn a drum pattern into a MIDI clip for a drum kit."""

from fractions import Fraction

from musictools.drums.drum_map import GENERAL_MIDI, DrumMap
from musictools.drums.pattern import BEATS_PER_BAR, DrumPattern
from musictools.midi import DRUM_CHANNEL, Clip, Note

HIT_LENGTH = Fraction(1, 4)
"""How long each hit's note lasts, in beats: a 16th. Drum samples usually play to the end
whatever the note length, so this matters only for kits set to stop with the note. A hit
that comes sooner on the same note cuts the one before short."""


def to_clip(
    pattern: DrumPattern,
    drum_map: DrumMap = GENERAL_MIDI,
    *,
    name: str = "",
    tempo: float | Fraction | None = None,
) -> Clip:
    """The pattern as a 4/4 clip on the drum channel, each hit on its instrument's note.

    If the map has no note for an instrument the pattern plays, a ValueError names every
    such instrument rather than leaving their hits out.
    """
    playing = [instrument for instrument, hits in pattern.tracks if hits]
    missing = drum_map.missing(playing)
    if missing:
        names = ", ".join(instrument.value for instrument in missing)
        raise ValueError(f"the drum map has no note for {names}; add them to the map")
    notes = [
        Note(drum_map[instrument], hit.position, HIT_LENGTH, hit.velocity)
        for instrument, hits in pattern.tracks
        for hit in hits
    ]
    return Clip(
        notes,
        pattern.length,
        name=name,
        channel=DRUM_CHANNEL,
        tempo=tempo,
        time_signature=(BEATS_PER_BAR, 4),
    )
