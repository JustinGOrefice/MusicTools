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


@dataclass(frozen=True, slots=True)
class ChordQuality:
    """A kind of chord: its name, how it is written after the root, and its notes as
    semitones above the root. Every kind has its fifth, of whatever size, third."""

    name: str
    symbol: str
    intervals: tuple[int, ...]


MAJOR_CHORD = ChordQuality("major", "", (0, 4, 7))
MINOR_CHORD = ChordQuality("minor", "m", (0, 3, 7))
DIMINISHED_CHORD = ChordQuality("diminished", "dim", (0, 3, 6))
AUGMENTED_CHORD = ChordQuality("augmented", "aug", (0, 4, 8))
DOMINANT_SEVENTH = ChordQuality("dominant seventh", "7", (0, 4, 7, 10))
MAJOR_SEVENTH = ChordQuality("major seventh", "maj7", (0, 4, 7, 11))
MINOR_SEVENTH = ChordQuality("minor seventh", "m7", (0, 3, 7, 10))
HALF_DIMINISHED_SEVENTH = ChordQuality("half-diminished seventh", "m7b5", (0, 3, 6, 10))
DIMINISHED_SEVENTH = ChordQuality("diminished seventh", "dim7", (0, 3, 6, 9))
SUSPENDED_SECOND = ChordQuality("suspended second", "sus2", (0, 2, 7))
SUSPENDED_FOURTH = ChordQuality("suspended fourth", "sus4", (0, 5, 7))

CHORD_QUALITIES = (
    MAJOR_CHORD,
    MINOR_CHORD,
    DIMINISHED_CHORD,
    AUGMENTED_CHORD,
    DOMINANT_SEVENTH,
    MAJOR_SEVENTH,
    MINOR_SEVENTH,
    HALF_DIMINISHED_SEVENTH,
    DIMINISHED_SEVENTH,
    SUSPENDED_SECOND,
    SUSPENDED_FOURTH,
)
"""Every kind of chord, in the order they are listed to the user."""

# What can follow a chord's root, as in F#m or Bbmaj7. Case matters: Cm is minor, CM major.
_CHORD_SYMBOLS = {quality.symbol: quality for quality in CHORD_QUALITIES} | {
    "M": MAJOR_CHORD,
    "maj": MAJOR_CHORD,
    "min": MINOR_CHORD,
    "°": DIMINISHED_CHORD,
    "o": DIMINISHED_CHORD,
    "+": AUGMENTED_CHORD,
    "M7": MAJOR_SEVENTH,
    "Δ": MAJOR_SEVENTH,
    "Δ7": MAJOR_SEVENTH,
    "min7": MINOR_SEVENTH,
    "ø": HALF_DIMINISHED_SEVENTH,
    "ø7": HALF_DIMINISHED_SEVENTH,
    "°7": DIMINISHED_SEVENTH,
    "o7": DIMINISHED_SEVENTH,
    "sus": SUSPENDED_FOURTH,
}
_CHORD_ROOT = re.compile(r"[A-G](#{1,2}|b{1,2})?")
_CHORD_NAME = re.compile(r"([A-Ga-g][#b]?)(.*)")
_CHORD_GAP = re.compile("[\\s,|\u2013-]+")  # spaces, commas, bars, dashes and en dashes
_NUMERAL_TEXT = re.compile(r"([#b]?)(VII|VI|IV|V|III|II|I|vii|vi|iv|v|iii|ii|i)(.*)")
_NUMERALS = ("I", "II", "III", "IV", "V", "VI", "VII")
_MAJOR_STEPS = (0, 2, 4, 5, 7, 9, 11)
_MINOR_STEPS = (0, 2, 3, 5, 7, 8, 10)
_MINOR_QUALITIES = frozenset(
    {MINOR_CHORD, MINOR_SEVENTH, DIMINISHED_CHORD, HALF_DIMINISHED_SEVENTH, DIMINISHED_SEVENTH}
)
# How a numeral is written after its letters, for each kind of chord.
_NUMERAL_SYMBOLS = {
    MAJOR_CHORD: "",
    MINOR_CHORD: "",
    DIMINISHED_CHORD: "°",
    AUGMENTED_CHORD: "+",
    DOMINANT_SEVENTH: "7",
    MAJOR_SEVENTH: "maj7",
    MINOR_SEVENTH: "7",
    HALF_DIMINISHED_SEVENTH: "ø7",
    DIMINISHED_SEVENTH: "°7",
    SUSPENDED_SECOND: "sus2",
    SUSPENDED_FOURTH: "sus4",
}
_A_CHORD = "a chord name such as F#m, D or Bbmaj7, or a numeral such as i, VI or bVII7"


def _check_quality(quality: ChordQuality) -> None:
    if not isinstance(quality, ChordQuality):
        raise TypeError(f"quality must be a ChordQuality such as MINOR_CHORD, not {quality!r}")


@dataclass(frozen=True, slots=True)
class Chord:
    """A chord: its root, such as F# or E#, and its kind, such as minor."""

    root: str
    quality: ChordQuality

    def __post_init__(self) -> None:
        if not isinstance(self.root, str) or not _CHORD_ROOT.fullmatch(self.root):
            raise ValueError(f"a chord's root must be a note such as F# or Bb, not {self.root!r}")
        _check_quality(self.quality)

    @classmethod
    def parse(cls, text: str) -> Chord:
        """Read a chord name such as "F#m", "D", "C#7" or "Bbmaj7"."""
        if not isinstance(text, str):
            raise TypeError(f"a chord must be a str such as 'F#m', not {text!r}")
        match = _CHORD_NAME.fullmatch(text.strip())
        if match is None or match[2] not in _CHORD_SYMBOLS:
            raise ValueError(f"{text.strip()!r} is not {_A_CHORD}")
        return cls(_tonic_named(match[1]), _CHORD_SYMBOLS[match[2]])

    def __str__(self) -> str:
        return f"{self.root}{self.quality.symbol}"

    @property
    def pitch_classes(self) -> tuple[int, ...]:
        """The chord's notes as pitch classes, root first."""
        root = _NATURALS[self.root[0]] + _accidentals(self.root[1:])
        return tuple((root + interval) % _OCTAVE for interval in self.quality.intervals)

    def in_key(self, key: Key) -> Chord:
        """The chord, whatever the key: a chord name does not depend on one."""
        return self


@dataclass(frozen=True, slots=True)
class Numeral:
    """A chord written as a Roman numeral, such as VI, bVII or V7: a chord on a degree of
    a key, which `in_key` turns into the chord itself.

    `degree` counts from 0 (I), and `shift` raises (1) or lowers (-1) the root a semitone.
    """

    degree: int
    shift: int
    quality: ChordQuality

    def __post_init__(self) -> None:
        if _check_int(self.degree, "degree") not in range(len(_NUMERALS)):
            raise ValueError(f"degree must be from 0 (I) to 6 (VII), not {self.degree}")
        if _check_int(self.shift, "shift") not in {-1, 0, 1}:
            raise ValueError(f"shift must be -1 (flat), 0 or 1 (sharp), not {self.shift}")
        _check_quality(self.quality)

    @classmethod
    def parse(cls, text: str) -> Numeral:
        """Read a numeral such as "VI", "bVII", "V7" or "vii°". Upper case is a major
        chord and lower case minor, unless a symbol after it says otherwise."""
        if not isinstance(text, str):
            raise TypeError(f"a numeral must be a str such as 'VI', not {text!r}")
        match = _NUMERAL_TEXT.fullmatch(text.strip())
        if match is None:
            raise ValueError(f"{text.strip()!r} is not {_A_CHORD}")
        accidental, numeral, symbol = match.groups()
        upper = numeral.isupper()
        if symbol in {"", "7"}:
            seventh = symbol == "7"
            if upper:
                quality = DOMINANT_SEVENTH if seventh else MAJOR_CHORD
            else:
                quality = MINOR_SEVENTH if seventh else MINOR_CHORD
        elif symbol in _CHORD_SYMBOLS:
            quality = _CHORD_SYMBOLS[symbol]
        else:
            raise ValueError(f"{text.strip()!r} is not {_A_CHORD}")
        shift = {"": 0, "#": 1, "b": -1}[accidental]
        return cls(_NUMERALS.index(numeral.upper()), shift, quality)

    def __str__(self) -> str:
        numeral = _NUMERALS[self.degree]
        if self.quality in _MINOR_QUALITIES:
            numeral = numeral.lower()
        accidental = {0: "", 1: "#", -1: "b"}[self.shift]
        return f"{accidental}{numeral}{_NUMERAL_SYMBOLS[self.quality]}"

    def in_key(self, key: Key) -> Chord:
        """The chord this numeral names in `key`. Its degree counts up the major scale in a
        major key and the natural minor scale in a minor one, whatever the key's scale:
        VI in F# minor, harmonic minor or phrygian is D.

        A flat on the third, sixth or seventh of a minor key names the note the key
        already has, so "i bVI bIII bVII" and "i VI III VII" are the same chords.

        The root is written on its degree's letter, as in E# for VII in F# major. Where that
        would take three sharps, as in F### for #III in D# major, it is G# instead.
        """
        minor = 3 in key.scale.intervals and 4 not in key.scale.intervals  # noqa: PLR2004  (the thirds)
        steps = _MINOR_STEPS if minor else _MAJOR_STEPS
        already_flat = minor and _MINOR_STEPS[self.degree] < _MAJOR_STEPS[self.degree]
        shift = 0 if already_flat and self.shift < 0 else self.shift
        root = (key.pitch_classes[0] + steps[self.degree] + shift) % _OCTAVE
        letter = _LETTERS[(_LETTERS.index(key.tonic[0]) + self.degree) % len(_LETTERS)]
        name = _spell(letter, root)
        if not _CHORD_ROOT.fullmatch(name):
            name = _SHARP_NAMES[root]
        return Chord(name, self.quality)


def parse_chord(text: str) -> Chord | Numeral:
    """Read one chord: a Roman numeral such as VI or bVII7, or a name such as F#m or Bbmaj7."""
    if not isinstance(text, str):
        raise TypeError(f"a chord must be a str such as 'F#m' or 'VI', not {text!r}")
    if _NUMERAL_TEXT.fullmatch(text.strip()):
        return Numeral.parse(text)
    return Chord.parse(text)


def parse_progression(text: str) -> tuple[Chord | Numeral, ...]:
    """Read chords one after another, apart by spaces, commas, bars or dashes: "i VI III
    VII", "F#m, D, A, E" or "i - iv - V". Numerals and names can be mixed."""
    if not isinstance(text, str):
        raise TypeError(f"a progression must be a str such as 'i VI III VII', not {text!r}")
    chords = [chord for chord in _CHORD_GAP.split(text) if chord]
    if not chords:
        raise ValueError("a progression needs at least one chord, such as 'i VI III VII'")
    return tuple(parse_chord(chord) for chord in chords)
