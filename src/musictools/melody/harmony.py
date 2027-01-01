"""Harmony: melodies that follow a chord progression, a chord a bar.

On beats 1 and 3 a melody plays a note of the bar's chord, and in between it is free to
use the rest of the scale. The progression plays from the start again until the melody
ends, so two chords over four bars alternate.
"""

import math
from collections.abc import Iterable, Sequence

from musictools.melody.rhythm import BEATS_PER_BAR
from musictools.midi import Note
from musictools.theory import Chord, Key, Numeral, parse_progression

_OCTAVE = 12
_STRONG_BEATS = 2  # beats 1 and 3 come every 2 beats
_FIFTH = 2  # every kind of chord has its fifth third


def chord_tones(chord: Chord, key: Key) -> frozenset[int]:
    """The chord's notes that are in `key`, as pitch classes: what a melody in the key can
    play over it."""
    return frozenset(chord.pitch_classes) & frozenset(key.pitch_classes)


def chord_homes(chord: Chord, key: Key) -> frozenset[int]:
    """Where a melody can come to rest over the chord: its root and fifth as far as `key`
    has them, or else any of its notes the key has."""
    ends = {chord.pitch_classes[0], chord.pitch_classes[_FIFTH]} & frozenset(key.pitch_classes)
    return frozenset(ends) or chord_tones(chord, key)


def progression_in_key(chords: str | Sequence[Chord | Numeral], key: Key) -> tuple[Chord, ...]:
    """The chords of a progression in `key`, read from text such as "i VI III VII" or
    "F#m D A E" if need be, with numerals turned into the chords they name.

    Every chord needs a note in the key, since a part in the key plays only its notes.
    """
    progression = parse_progression(chords) if isinstance(chords, str) else tuple(chords)
    if not progression:
        raise ValueError("a progression needs at least one chord, such as 'i VI III VII'")
    for chord in progression:
        if not isinstance(chord, Chord | Numeral):
            raise TypeError(f"a progression holds Chord and Numeral values, not {chord!r}")
    in_key = tuple(chord.in_key(key) for chord in progression)
    for chord in in_key:
        if not chord_tones(chord, key):
            raise ValueError(f"{chord} has none of the notes of {key} to play over it")
    return in_key


def chords_by_bar(progression: Sequence[Chord], bars: int) -> tuple[Chord, ...]:
    """A chord for each of `bars` bars: the progression from the start, over and over.
    A progression longer than `bars` is refused, as some of it would never play."""
    if len(progression) > bars:
        length = "1 bar" if bars == 1 else f"{bars} bars"
        raise ValueError(f"{len(progression)} chords do not fit in {length}, at one chord a bar")
    return tuple(progression[bar % len(progression)] for bar in range(bars))


def strong_beats(note: Note) -> range:
    """The beats 1 and 3, counted in beats from the start, that the note sounds on."""
    first = math.ceil(note.start / _STRONG_BEATS) * _STRONG_BEATS
    return range(first, math.ceil(note.end), _STRONG_BEATS)


def _fitted(note: Note, under: list[frozenset[int]], reach: Sequence[int]) -> Note:
    """The note, or the nearest note in `reach` to it that fits the chords it sounds over
    on beats 1 and 3, given as their tones."""
    if not under:
        return note
    wanted = frozenset.intersection(*under) or under[0]
    if note.pitch % _OCTAVE in wanted:
        return note
    pitch = min(
        (pitch for pitch in reach if pitch % _OCTAVE in wanted),
        key=lambda pitch: (abs(pitch - note.pitch), pitch),
    )
    return Note(pitch, note.start, note.duration, note.velocity)


def fit_to_chords(
    notes: Iterable[Note], tones: Sequence[frozenset[int]], reach: Sequence[int]
) -> list[Note]:
    """The notes, with each one that sounds on beat 1 or 3 but is not a note of the chord
    there moved to the nearest one in `reach` (the lower of two as near).

    `tones` gives each bar's chord tones as pitch classes. A note held over beats with
    different chords takes a note they share if there is one, or else one of the first.
    """
    return [
        _fitted(note, [tones[beat // BEATS_PER_BAR] for beat in strong_beats(note)], reach)
        for note in notes
    ]
