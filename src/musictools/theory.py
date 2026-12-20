"""Pitches, scales and keys: the music theory the melody generator works from.

Pitches are MIDI note numbers. Names follow Ableton Live, where middle C (MIDI 60) is C3,
so MIDI 0 is C-2 and MIDI 127 is G8. Scale degrees count from 0, the tonic.
"""

import re
from dataclasses import dataclass

LOWEST_PITCH = 0
HIGHEST_PITCH = 127

_OCTAVE = 12
_OCTAVE_OFFSET = 2  # MIDI 0 is in octave -2, so octave n starts at (n + 2) * 12
_NATURALS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
_LETTERS = "CDEFGAB"
_SHARP_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
_FLAT_NAMES = ("C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B")
_PITCH_NAME = re.compile(r"([A-Ga-g])(#{1,2}|b{1,2})?(-?\d+)")
_KEY_TEXT = re.compile(r"([A-Za-z][#b]?)\s*(.*)")

TONICS = (
    "C", "C#", "Db", "D", "D#", "Eb", "E", "F", "F#",
    "Gb", "G", "G#", "Ab", "A", "A#", "Bb", "B",
)  # fmt: skip
"""The tonics a key can have, spelled as they are accepted and shown."""


def _check_int(value: int, what: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{what} must be an int, not {value!r}")
    return value


def _check_pitch(pitch: int) -> int:
    _check_int(pitch, "a pitch (a MIDI note number)")
    if not LOWEST_PITCH <= pitch <= HIGHEST_PITCH:
        raise ValueError(f"pitch must be from {LOWEST_PITCH} to {HIGHEST_PITCH}, not {pitch}")
    return pitch


def _accidentals(text: str) -> int:
    return text.count("#") - text.count("b")


def _spell(letter: str, pitch_class: int) -> str:
    """Name a pitch class with the given letter, adding sharps or flats to reach it."""
    offset = (pitch_class - _NATURALS[letter] + 6) % _OCTAVE - 6
    return letter + ("#" * offset if offset >= 0 else "b" * -offset)


def pitch_name(pitch: int, *, flats: bool = False) -> str:
    """Name a MIDI pitch, such as C3 for 60, using sharps for black keys or else flats."""
    _check_pitch(pitch)
    names = _FLAT_NAMES if flats else _SHARP_NAMES
    return f"{names[pitch % _OCTAVE]}{pitch // _OCTAVE - _OCTAVE_OFFSET}"


def parse_pitch(text: str) -> int:
    """The MIDI pitch of a name such as F#3, Bb2 or C-2. Middle C is C3."""
    if not isinstance(text, str):
        raise TypeError(f"a note name must be a str such as 'C3', not {text!r}")
    match = _PITCH_NAME.fullmatch(text.strip())
    if match is None:
        raise ValueError(f"{text!r} is not a note name like C3, F#2 or Bb-1")
    letter, accidentals, octave = match.groups()
    pitch = _NATURALS[letter.upper()] + _accidentals(accidentals or "")
    pitch += (int(octave) + _OCTAVE_OFFSET) * _OCTAVE
    if not LOWEST_PITCH <= pitch <= HIGHEST_PITCH:
        raise ValueError(f"{text.strip()} is outside the MIDI range, C-2 to G8")
    return pitch


@dataclass(frozen=True, slots=True)
class Scale:
    """A scale: its notes as semitones above the tonic, and the letters to spell them.

    `letters` gives, for each note, how many letters above the tonic's letter it is
    written, so F minor's sixth is spelled Db, not C#.
    """

    name: str
    intervals: tuple[int, ...]
    letters: tuple[int, ...]

    def __len__(self) -> int:
        return len(self.intervals)


_SEVEN_LETTERS = (0, 1, 2, 3, 4, 5, 6)
MAJOR = Scale("major", (0, 2, 4, 5, 7, 9, 11), _SEVEN_LETTERS)
NATURAL_MINOR = Scale("minor", (0, 2, 3, 5, 7, 8, 10), _SEVEN_LETTERS)
HARMONIC_MINOR = Scale("harmonic minor", (0, 2, 3, 5, 7, 8, 11), _SEVEN_LETTERS)
DORIAN = Scale("dorian", (0, 2, 3, 5, 7, 9, 10), _SEVEN_LETTERS)
PHRYGIAN = Scale("phrygian", (0, 1, 3, 5, 7, 8, 10), _SEVEN_LETTERS)
MINOR_PENTATONIC = Scale("minor pentatonic", (0, 3, 5, 7, 10), (0, 2, 3, 4, 6))
MAJOR_PENTATONIC = Scale("major pentatonic", (0, 2, 4, 7, 9), (0, 1, 2, 4, 5))
BLUES = Scale("blues", (0, 3, 5, 6, 7, 10), (0, 2, 3, 4, 4, 6))  # the blue note is a flat 5

SCALES = (
    MAJOR,
    NATURAL_MINOR,
    HARMONIC_MINOR,
    DORIAN,
    PHRYGIAN,
    MINOR_PENTATONIC,
    MAJOR_PENTATONIC,
    BLUES,
)
"""Every scale, in the order they are listed to the user."""

_SCALE_NAMES = {scale.name: scale for scale in SCALES} | {
    "min": NATURAL_MINOR,
    "natural minor": NATURAL_MINOR,
    "aeolian": NATURAL_MINOR,
    "maj": MAJOR,
    "ionian": MAJOR,
}
# Shorthand where case matters, as in chord symbols: Am is A minor, but CM is C major.
_CASED_SCALE_NAMES = {"m": NATURAL_MINOR, "M": MAJOR}


def _scale_named(text: str) -> Scale:
    if text.strip() in _CASED_SCALE_NAMES:
        return _CASED_SCALE_NAMES[text.strip()]
    name = " ".join(text.lower().replace("-", " ").replace("_", " ").split())
    if name not in _SCALE_NAMES:
        choices = ", ".join(scale.name for scale in SCALES)
        raise ValueError(f"unknown scale {text.strip()!r}; choose one of: {choices}")
    return _SCALE_NAMES[name]


def _tonic_named(text: str) -> str:
    tonic = text.strip()[:1].upper() + text.strip()[1:].lower()
    if tonic not in TONICS:
        raise ValueError(f"unknown tonic {text.strip()!r}; choose one of: {', '.join(TONICS)}")
    return tonic


def parse_tonic(text: str) -> str:
    """Read a tonic on its own, such as "F#" or "bb", spelled as in `TONICS`."""
    if not isinstance(text, str):
        raise TypeError(f"a tonic must be a str such as 'F#', not {text!r}")
    return _tonic_named(text)


@dataclass(frozen=True, slots=True)
class Key:
    """A tonic and a scale, such as F# minor. The tonic is spelled as in `TONICS`."""

    tonic: str
    scale: Scale

    def __post_init__(self) -> None:
        if not isinstance(self.tonic, str):
            raise TypeError(f"tonic must be a str such as 'F#', not {self.tonic!r}")
        if not isinstance(self.scale, Scale):
            raise TypeError(f"scale must be a Scale such as MAJOR, not {self.scale!r}")
        object.__setattr__(self, "tonic", _tonic_named(self.tonic))

    @classmethod
    def parse(cls, text: str) -> Key:
        """Read a key such as "F# minor", "C phrygian" or "Bbm". Plain minor is natural."""
        if not isinstance(text, str):
            raise TypeError(f"a key must be a str such as 'F# minor', not {text!r}")
        match = _KEY_TEXT.fullmatch(text.strip())
        if match is None:
            raise ValueError(f"{text!r} is not a key like 'F# minor' or 'C phrygian'")
        tonic, scale = match.groups()
        tonic = _tonic_named(tonic)
        if not scale:
            choices = ", ".join(s.name for s in SCALES)
            raise ValueError(f"give a scale after the tonic in {text.strip()!r}: {choices}")
        return cls(tonic, _scale_named(scale))

    def __str__(self) -> str:
        return f"{self.tonic} {self.scale.name}"

    def __contains__(self, pitch: object) -> bool:
        """Whether a MIDI pitch is in the key. Anything that is not one is not."""
        return (
            isinstance(pitch, int)
            and not isinstance(pitch, bool)
            and LOWEST_PITCH <= pitch <= HIGHEST_PITCH
            and pitch % _OCTAVE in self.pitch_classes
        )

    @property
    def pitch_classes(self) -> tuple[int, ...]:
        """The scale's notes as pitch classes (0 is C, 11 is B), starting at the tonic."""
        root = _NATURALS[self.tonic[0]] + _accidentals(self.tonic[1:])
        return tuple((root + interval) % _OCTAVE for interval in self.scale.intervals)

    def note_names(self) -> tuple[str, ...]:
        """The scale's notes spelled for this key, such as F G Ab Bb C Db Eb for F minor."""
        first = _LETTERS.index(self.tonic[0])
        return tuple(
            _spell(_LETTERS[(first + step) % len(_LETTERS)], pitch_class)
            for step, pitch_class in zip(self.scale.letters, self.pitch_classes, strict=True)
        )

    def pitch(self, degree: int, octave: int = 3) -> int:
        """The MIDI pitch of a scale degree, counted from the tonic in the given octave.

        Degree 0 is the tonic. Degrees past the end of the scale carry on into the octaves
        above, and negative degrees go below: in C major, degree 7 is the C an octave up
        and degree -1 is the B below.
        """
        _check_int(degree, "degree")
        _check_int(octave, "octave")
        octaves, index = divmod(degree, len(self.scale))
        root = (octave + _OCTAVE_OFFSET) * _OCTAVE + self.pitch_classes[0]
        pitch = root + octaves * _OCTAVE + self.scale.intervals[index]
        if not LOWEST_PITCH <= pitch <= HIGHEST_PITCH:
            raise ValueError(
                f"degree {degree} of {self} from octave {octave} is outside the MIDI range"
            )
        return pitch

    def degree_of(self, pitch: int) -> int:
        """Which degree of the scale a pitch is, from 0 (the tonic), in any octave."""
        _check_pitch(pitch)
        if pitch not in self:
            raise ValueError(f"{pitch_name(pitch)} is not in {self}")
        return self.pitch_classes.index(pitch % _OCTAVE)

    def pitches(self, low: int, high: int) -> list[int]:
        """Every pitch of the key from `low` to `high`, both included, lowest first."""
        _check_pitch(low)
        _check_pitch(high)
        if low > high:
            raise ValueError(f"low ({low}) must not be above high ({high})")
        return [pitch for pitch in range(low, high + 1) if pitch in self]

    def nearest(self, pitch: int) -> int:
        """The pitch of the key nearest to any pitch; between two equally near, the lower."""
        _check_pitch(pitch)
        # No scale here leaves a gap wider than 3 semitones, so a 7-semitone window, even
        # one cut short at the end of the MIDI range, always holds a note of the key.
        window = range(
            max(LOWEST_PITCH, pitch - _OCTAVE // 2), min(HIGHEST_PITCH, pitch + _OCTAVE // 2) + 1
        )
        return min((p for p in window if p in self), key=lambda p: (abs(p - pitch), p))
