"""Melody styles: the scales, register, rhythm and forms of each style's melodies.

Each style plays with the same feel as its drums, from `musictools.drums.STYLE_FEELS`, so
a boom bap melody swings by the same amount as a boom bap beat. A melody in no style has
the default motif settings and is played straight. Every drum style has a melody style,
in `MELODY_STYLES`.
"""

import random
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from fractions import Fraction
from itertools import pairwise

from musictools.checks import check_int
from musictools.drums.feel import STYLE_FEELS
from musictools.drums.presets import STYLE_NAMES, Style
from musictools.feel import humanize_notes, swing_notes
from musictools.melody.harmony import chords_by_bar, progression_in_key
from musictools.melody.motif import check_key
from musictools.melody.phrase import PHRASE_BARS, Form, build_phrase
from musictools.melody.rhythm import Grid
from musictools.melody.settings import MotifSettings
from musictools.midi import BEATS_PER_BAR, Clip, Note
from musictools.theory import (
    DORIAN,
    HARMONIC_MINOR,
    MAJOR,
    MINOR_PENTATONIC,
    NATURAL_MINOR,
    PHRYGIAN,
    SCALES,
    Chord,
    Key,
    Numeral,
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
    # G-funk: a high, sustained synth lead over the funk bass. Few notes, on 8ths, each
    # held until the next and over the bar line, rarely repeated; loosened like the
    # drums. The lead often answers itself, as call and response, and rests where a
    # variation drops a note or the answer starts late.
    Style.WEST_COAST: MelodyStyle(
        scales=(MINOR_PENTATONIC, DORIAN),
        motif=MotifSettings(
            grid=Grid.EIGHTH,
            octave=4,
            density=0.25,
            syncopation=0.35,
            repeats=0.1,
            staccato=0,
            legato=True,
        ),
        forms=(Form.ABAB, Form.AA1AA2),
    ),
    # Crunk: a short, hard synth riff in minor over the straight, full-time drums: 16ths,
    # about four a bar, many of them short stabs and repeated notes. Each bar of the motif
    # plays the same rhythm, so in an 8-bar melody the second bar answers the first in its
    # rhythm, and the loop comes round almost unchanged.
    Style.CRUNK: MelodyStyle(
        scales=(NATURAL_MINOR, HARMONIC_MINOR),
        motif=MotifSettings(
            grid=Grid.SIXTEENTH,
            octave=3,
            density=0.25,
            syncopation=0.2,
            leaps=0.25,
            repeats=0.45,
            staccato=0.5,
            ostinato=True,
        ),
        forms=(Form.AAAB, Form.AA1AA2),
    ),
    # Memphis, and the American phonk that grew from it: in half time like the drums, on
    # 8ths. A short, dark riff for bells, piano or a pitched cowbell: about 3 notes a bar,
    # often short and repeated, on a few notes from the tonic up to the minor sixth, where
    # minor and Phrygian have their half steps. It loops: the riff three times, then once
    # more with a new ending.
    Style.MEMPHIS: MelodyStyle(
        scales=(PHRYGIAN, NATURAL_MINOR),
        motif=MotifSettings(
            grid=Grid.EIGHTH,
            octave=3,
            span=8,
            density=0.4,
            syncopation=0.5,
            leaps=0.1,
            repeats=0.3,
            staccato=0.5,
        ),
        forms=(Form.AAAB,),
    ),
    # New Orleans bounce, in full time: a high bell arpeggio that loops over the drums,
    # up and down through the chord on most 8ths, riding the claps. Each note is struck
    # short, with few repeats and no leaps; every section starts the same way, so the
    # figure keeps coming round.
    Style.BOUNCE: MelodyStyle(
        scales=(MINOR_PENTATONIC, NATURAL_MINOR),
        motif=MotifSettings(
            grid=Grid.EIGHTH,
            octave=4,
            density=0.8,
            syncopation=0.4,
            leaps=0,
            repeats=0.05,
            arpeggio=0.85,
            staccato=0.5,
        ),
        forms=(Form.AAAB, Form.ABAB),
    ),
    # Electro and old-school 808 rap: a synth riff as a step sequencer clocked by the drum
    # machine plays it. Machine-straight 16ths in full time, every step as likely as the
    # next, nearly every note cut short; a few pitches, repeated, stepped or moving
    # through the chord, in minor or Phrygian. The riff loops, or comes back moved up or
    # down or with a note changed.
    Style.ELECTRO: MelodyStyle(
        scales=(NATURAL_MINOR, PHRYGIAN),
        motif=MotifSettings(
            grid=Grid.SIXTEENTH,
            octave=3,
            density=0.5,
            syncopation=0.5,
            leaps=0.1,
            repeats=0.3,
            arpeggio=0.3,
            staccato=1,
        ),
        forms=(Form.AAAB, Form.AA1AA2),
    ),
    # Jersey club, in full time: short stabs on straight 16ths that play with the five
    # kicks. They start with the first four, on 1, 2, 3 and the a of 3, or on the and of 1
    # or the and of 2, the only places between the kicks an 8th clear of them. A stab a
    # 16th from a kick sounds like a flam, and the and of 4 is left to the kick and the 808.
    # A narrow minor line, often one note repeated, now and then a wider leap, looping
    # with little change.
    Style.JERSEY_CLUB: MelodyStyle(
        scales=(NATURAL_MINOR, MINOR_PENTATONIC),
        motif=MotifSettings(
            grid=Grid.SIXTEENTH,
            octave=3,
            density=0.7,
            syncopation=0.35,
            leaps=0.15,
            largest_leap=12,
            repeats=0.4,
            staccato=0.8,
            starts_on=(0, Fraction(1, 2), 1, Fraction(3, 2), 2, Fraction(11, 4)),
        ),
        forms=(Form.AAAB, Form.ABAB),
    ),
}
"""Each style's melody settings."""

MELODY_STYLE_NAMES = STYLE_NAMES
"""The styles melodies come in, as the command line names them: every drum style."""

_PLAIN = MelodyStyle(scales=SCALES, motif=MotifSettings(), forms=tuple(Form))
"""A melody in no style: the default motif settings and any form. Its key gives the scale."""


@dataclass(frozen=True, slots=True)
class Melody:
    """A generated melody, with the key and form it was made in, and the chords it
    follows, if it was given any."""

    clip: Clip
    key: Key
    form: Form
    chords: tuple[Chord, ...] = ()


def _one_at_a_time(notes: Iterable[Note], length: Fraction) -> list[Note]:
    """Cut each note short where the next one starts, and the last at `length`."""
    ordered = sorted(notes, key=lambda note: note.start)
    ends = [note.start for note in ordered[1:]] + [length]
    return [
        Note(note.pitch, note.start, min(note.end, end) - note.start, note.velocity)
        for note, end in zip(ordered, ends, strict=True)
    ]


def _rejoined(before: Sequence[Note], after: Sequence[Note]) -> list[Note]:
    """`after`, the notes of `before` with their starts moved by the feel, with each note
    that ran into the next in `before` running into it again.

    The feel moves each start by its own amount and keeps each length, which opens gaps
    of a few ticks between notes that touched, so a legato line would come out with
    breaks a few milliseconds long between its notes.
    """
    joined = list(after)
    for index, (note, following) in enumerate(pairwise(before)):
        if note.end == following.start:
            moved = joined[index]
            end = joined[index + 1].start
            joined[index] = Note(moved.pitch, moved.start, end - moved.start, moved.velocity)
    return joined


def _check_style(style: Style | None, key: Key | str, settings: MotifSettings | None) -> None:
    if style is not None and not isinstance(style, Style):
        raise TypeError(f"style must be a Style, such as Style.TRAP, or None, not {style!r}")
    if style is None and isinstance(key, str):
        raise ValueError(
            f"a tonic alone needs a style to choose its scale; give a key such as '{key} minor'"
        )
    if settings is not None and not isinstance(settings, MotifSettings):
        raise TypeError(f"settings must be MotifSettings or None, not {settings!r}")


def generate_melody(  # noqa: PLR0913  (each is a separate option, all but three keywords)
    style: Style | None,
    key: Key | str,
    seed: int,
    *,
    bars: int = 4,
    settings: MotifSettings | None = None,
    chords: str | Sequence[Chord | Numeral] | None = None,
) -> Melody:
    """A melody in a style: a 4 or 8 bar phrase played with the style's feel.

    `key` is a Key, which sets the scale whatever the style's, or just a tonic such as
    "F#", to use one of the style's scales. The seed picks the scale and one of the
    style's forms, then makes the phrase, swings it and loosens its timing as the
    style's drums do, so the same arguments always give the same melody. With legato
    motif settings, notes that ran into each other before their timing was loosened
    still do after it. The seed draws a scale even when `key` has one, so a melody whose
    seed picked F# minor comes out the same when asked for in F# minor.

    `settings` replaces the style's motif settings, keeping its scales, forms and feel.
    With no style, the melody has the default motif settings and any form, and is
    played straight; `key` then needs its scale.

    `chords` is a progression to follow, a chord a bar, such as "i VI III VII" or
    "F#m D A E". Numerals are read in the melody's key, once the seed has chosen its
    scale (see `musictools.melody.harmony`). Without chords, nothing changes.
    """
    _check_style(style, key, settings)
    check_int(seed, "seed")
    if check_int(bars, "bars") not in PHRASE_BARS:
        raise ValueError(f"a melody must be 4 or 8 bars, not {bars}")
    preset = _PLAIN if style is None else MELODY_STYLES[style]
    rng = random.Random(seed)
    scale = rng.choice(preset.scales)
    if isinstance(key, str):
        key = Key(key, scale)
    check_key(key)
    progression = () if chords is None else progression_in_key(chords, key)
    by_bar = chords_by_bar(progression, bars) if progression else None
    form = rng.choice(preset.forms)
    motif = preset.motif if settings is None else settings
    phrase = build_phrase(rng, key, form, bars, motif, chords=by_bar)
    notes = list(phrase.notes)
    if style is not None:
        feel = STYLE_FEELS[style]
        swung = swing_notes(notes, feel.swing, feel.swing_unit)
        notes = humanize_notes(swung, rng, timing_spread=feel.timing_spread, length=phrase.length)
        if motif.legato:
            notes = _rejoined(swung, notes)
    clip = Clip(
        _one_at_a_time(notes, phrase.length),
        phrase.length,
        time_signature=(BEATS_PER_BAR, 4),
    )
    return Melody(clip, key, form, progression)
