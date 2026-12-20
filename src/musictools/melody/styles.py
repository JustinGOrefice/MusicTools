"""Melody styles: the scales, register, rhythm and forms of each style's melodies.

Each style plays with the same feel as its drums, from `musictools.drums.STYLE_FEELS`, so
a boom bap melody swings by the same amount as a boom bap beat.
"""

import random
from collections.abc import Iterable
from dataclasses import dataclass
from fractions import Fraction

from musictools.drums.feel import STYLE_FEELS
from musictools.drums.presets import Style
from musictools.feel import humanize_notes, swing_notes
from musictools.melody.motif import check_key
from musictools.melody.phrase import PHRASE_BARS, Form, build_phrase
from musictools.melody.rhythm import BEATS_PER_BAR, Grid
from musictools.melody.settings import MotifSettings, check_int
from musictools.midi import Clip, Note
from musictools.theory import (
    DORIAN,
    HARMONIC_MINOR,
    MAJOR,
    MINOR_PENTATONIC,
    NATURAL_MINOR,
    PHRYGIAN,
    Key,
    Scale,
)


@dataclass(frozen=True, slots=True)
class MelodyStyle:
    """How a style's melodies go: the scales and forms the seed picks from, and the
    settings for the motif, which set the register, rhythm and shape."""

    scales: tuple[Scale, ...]
    motif: MotifSettings
    forms: tuple[Form, ...]


MELODY_STYLES = {
    # In half time, as the drums are felt: on 8ths, the 16ths of the half-time beat. Dark
    # and sparse, high up: room for bells and plucks over the 808, with short notes and
    # repeated ones.
    Style.TRAP: MelodyStyle(
        scales=(HARMONIC_MINOR, PHRYGIAN),
        motif=MotifSettings(
            grid=Grid.EIGHTH,
            octave=4,
            density=0.45,
            syncopation=0.4,
            leaps=0.15,
            repeats=0.4,
            staccato=0.4,
        ),
        forms=(Form.AAAB, Form.AA1AA2),
    ),
    # Mid register, swung with the drums, mostly stepwise.
    Style.BOOM_BAP: MelodyStyle(
        scales=(DORIAN, MINOR_PENTATONIC),
        motif=MotifSettings(octave=3, density=0.4, syncopation=0.35),
        forms=(Form.AAAB, Form.ABAB),
    ),
    # US drill, in half time like trap: quarter-note triplets, the 8th-note triplets of
    # the half-time beat, with wide leaps, up to an octave, in minor.
    Style.DRILL: MelodyStyle(
        scales=(NATURAL_MINOR, HARMONIC_MINOR),
        motif=MotifSettings(
            grid=Grid.QUARTER_TRIPLET,
            octave=3,
            span=15,
            density=0.5,
            syncopation=0.4,
            leaps=0.35,
            largest_leap=12,
            repeats=0.15,
            staccato=0.3,
        ),
        forms=(Form.AAAB, Form.ABAB),
    ),
    # Laid back: unhurried 8ths, loosened like the drums, held notes moving through the
    # chord like an arpeggio.
    Style.LOFI: MelodyStyle(
        scales=(DORIAN, MAJOR),
        motif=MotifSettings(
            grid=Grid.EIGHTH,
            octave=3,
            density=0.45,
            syncopation=0.4,
            leaps=0.1,
            repeats=0.1,
            arpeggio=0.5,
            staccato=0.15,
        ),
        forms=(Form.AA1AA2, Form.ABAB),
    ),
}
"""Each style's melody settings."""


@dataclass(frozen=True, slots=True)
class Melody:
    """A generated melody, with the key and form it was made in."""

    clip: Clip
    key: Key
    form: Form


def _one_at_a_time(notes: Iterable[Note], length: Fraction) -> list[Note]:
    """Cut each note short where the next one starts, and the last at `length`."""
    ordered = sorted(notes, key=lambda note: note.start)
    ends = [note.start for note in ordered[1:]] + [length]
    return [
        Note(note.pitch, note.start, min(note.end, end) - note.start, note.velocity)
        for note, end in zip(ordered, ends, strict=True)
    ]


def generate_melody(style: Style, key: Key | str, seed: int, *, bars: int = 4) -> Melody:
    """A melody in a style: a 4 or 8 bar phrase played with the style's feel.

    `key` is a Key, which sets the scale whatever the style's, or just a tonic such as
    "F#", to use one of the style's scales. The seed picks the scale and one of the
    style's forms, then makes the phrase, swings it and loosens its timing as the
    style's drums do, so the same arguments always give the same melody.
    """
    if not isinstance(style, Style):
        raise TypeError(f"style must be a Style, such as Style.TRAP, not {style!r}")
    check_int(seed, "seed")
    if check_int(bars, "bars") not in PHRASE_BARS:
        raise ValueError(f"a melody must be 4 or 8 bars, not {bars}")
    preset = MELODY_STYLES[style]
    rng = random.Random(seed)
    if isinstance(key, str):
        key = Key(key, rng.choice(preset.scales))
    check_key(key)
    form = rng.choice(preset.forms)
    phrase = build_phrase(rng, key, form, bars, preset.motif)
    feel = STYLE_FEELS[style]
    notes = swing_notes(phrase.notes, feel.swing, feel.swing_unit)
    notes = humanize_notes(notes, rng, timing_spread=feel.timing_spread, length=phrase.length)
    clip = Clip(
        _one_at_a_time(notes, phrase.length),
        phrase.length,
        time_signature=(BEATS_PER_BAR, 4),
    )
    return Melody(clip, key, form)
