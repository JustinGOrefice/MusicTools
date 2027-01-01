import itertools
from collections.abc import Callable

import pytest

from musictools.theory import (
    AUGMENTED_CHORD,
    BLUES,
    CHORD_QUALITIES,
    DIMINISHED_CHORD,
    DIMINISHED_SEVENTH,
    DOMINANT_SEVENTH,
    DORIAN,
    HALF_DIMINISHED_SEVENTH,
    HARMONIC_MINOR,
    HIGHEST_PITCH,
    LOWEST_PITCH,
    MAJOR,
    MAJOR_CHORD,
    MAJOR_PENTATONIC,
    MAJOR_SEVENTH,
    MINOR_CHORD,
    MINOR_PENTATONIC,
    MINOR_SEVENTH,
    NATURAL_MINOR,
    PHRYGIAN,
    SCALES,
    SUSPENDED_FOURTH,
    SUSPENDED_SECOND,
    TONICS,
    Chord,
    ChordQuality,
    Key,
    Numeral,
    Scale,
    octave_start,
    parse_chord,
    parse_pitch,
    parse_progression,
    parse_tonic,
    pitch_name,
)

ALL_KEYS = [Key(tonic, scale) for tonic, scale in itertools.product(TONICS, SCALES)]
ALL_PITCHES = range(LOWEST_PITCH, HIGHEST_PITCH + 1)


# Note names


@pytest.mark.parametrize(
    ("pitch", "sharp", "flat"),
    [
        (60, "C3", "C3"),
        (0, "C-2", "C-2"),
        (127, "G8", "G8"),
        (61, "C#3", "Db3"),
        (46, "A#1", "Bb1"),
        (11, "B-2", "B-2"),
        (12, "C-1", "C-1"),
    ],
)
def test_pitch_names_follow_ableton(pitch: int, sharp: str, flat: str) -> None:
    assert pitch_name(pitch) == sharp
    assert pitch_name(pitch, flats=True) == flat


@pytest.mark.parametrize("octave", range(-2, 9))
def test_an_octave_starts_on_its_c(octave: int) -> None:
    assert octave_start(octave) == parse_pitch(f"C{octave}") == (octave + 2) * 12


@pytest.mark.parametrize(
    ("text", "pitch"),
    [
        ("C3", 60),
        ("c3", 60),
        (" F#3 ", 66),
        ("Bb2", 58),
        ("bb1", 46),
        ("C-2", 0),
        ("G8", 127),
        ("B#2", 60),
        ("Cb3", 59),
        ("F##3", 67),
        ("Ebb3", 62),
    ],
)
def test_parse_pitch(text: str, pitch: int) -> None:
    assert parse_pitch(text) == pitch


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("H3", "not a note name"),
        ("C", "not a note name"),
        ("", "not a note name"),
        ("C#b3", "not a note name"),
        ("C###3", "not a note name"),
        ("G#8", "outside the MIDI range"),
        ("Cb-2", "outside the MIDI range"),
        ("C9", "outside the MIDI range"),
    ],
)
def test_parse_pitch_refuses_bad_names(text: str, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        parse_pitch(text)


@pytest.mark.parametrize("flats", [False, True])
def test_every_pitch_name_reads_back(flats: bool) -> None:
    assert [parse_pitch(pitch_name(p, flats=flats)) for p in ALL_PITCHES] == list(ALL_PITCHES)


@pytest.mark.parametrize(
    ("pitch", "error"),
    [(-1, ValueError), (128, ValueError), (True, TypeError), (60.0, TypeError)],
)
def test_pitch_name_refuses_bad_pitches(pitch: int, error: type[Exception]) -> None:
    with pytest.raises(error):
        pitch_name(pitch)


# Scales, spelled in keys with sharps and with flats


@pytest.mark.parametrize(
    ("key", "notes"),
    [
        ("C major", "C D E F G A B"),
        ("Bb major", "Bb C D Eb F G A"),
        ("E major", "E F# G# A B C# D#"),
        ("A minor", "A B C D E F G"),
        ("F minor", "F G Ab Bb C Db Eb"),
        ("F# minor", "F# G# A B C# D E"),
        ("Eb minor", "Eb F Gb Ab Bb Cb Db"),
        ("A harmonic minor", "A B C D E F G#"),
        ("D harmonic minor", "D E F G A Bb C#"),
        ("G# harmonic minor", "G# A# B C# D# E F##"),
        ("D dorian", "D E F G A B C"),
        ("Eb dorian", "Eb F Gb Ab Bb C Db"),
        ("E phrygian", "E F G A B C D"),
        ("C phrygian", "C Db Eb F G Ab Bb"),
        ("A minor pentatonic", "A C D E G"),
        ("Bb minor pentatonic", "Bb Db Eb F Ab"),
        ("C major pentatonic", "C D E G A"),
        ("Eb major pentatonic", "Eb F G Bb C"),
        ("A blues", "A C D Eb E G"),
        ("E blues", "E G A Bb B D"),
    ],
)
def test_scales_spell_their_notes_in_key(key: str, notes: str) -> None:
    assert " ".join(Key.parse(key).note_names()) == notes


@pytest.mark.parametrize("key", ALL_KEYS, ids=str)
def test_spelling_matches_pitches_in_every_key(key: Key) -> None:
    spelled = [parse_pitch(f"{name}3") % 12 for name in key.note_names()]

    assert spelled == list(key.pitch_classes)
    assert key.note_names()[0] == key.tonic


@pytest.mark.parametrize("scale", SCALES, ids=lambda s: s.name)
def test_scales_are_well_formed(scale: Scale) -> None:
    assert scale.intervals[0] == 0
    assert list(scale.intervals) == sorted(set(scale.intervals))
    assert max(scale.intervals) < 12
    assert len(scale.letters) == len(scale)
    gaps = [b - a for a, b in itertools.pairwise([*scale.intervals, 12])]
    assert max(gaps) <= 3


# Parsing keys


@pytest.mark.parametrize(
    ("text", "tonic", "scale"),
    [
        ("F# minor", "F#", NATURAL_MINOR),
        ("f# Minor", "F#", NATURAL_MINOR),
        ("  Bb   major ", "Bb", MAJOR),
        ("C phrygian", "C", PHRYGIAN),
        ("Am", "A", NATURAL_MINOR),
        ("Bbm", "Bb", NATURAL_MINOR),
        ("F# m", "F#", NATURAL_MINOR),
        ("CM", "C", MAJOR),
        ("F#M", "F#", MAJOR),
        ("Amin", "A", NATURAL_MINOR),
        ("Ebmaj", "Eb", MAJOR),
        ("C MAJ", "C", MAJOR),
        ("E natural minor", "E", NATURAL_MINOR),
        ("A aeolian", "A", NATURAL_MINOR),
        ("G ionian", "G", MAJOR),
        ("D harmonic minor", "D", HARMONIC_MINOR),
        ("G harmonic-minor", "G", HARMONIC_MINOR),
        ("C minor_pentatonic", "C", MINOR_PENTATONIC),
        ("D Dorian", "D", DORIAN),
        ("Eb major pentatonic", "Eb", MAJOR_PENTATONIC),
        ("B blues", "B", BLUES),
    ],
)
def test_keys_parse_from_text(text: str, tonic: str, scale: Scale) -> None:
    key = Key.parse(text)

    assert key == Key(tonic, scale)
    assert (key.tonic, key.scale) == (tonic, scale)


def test_a_key_prints_as_it_parses() -> None:
    for key in ALL_KEYS:
        assert Key.parse(str(key)) == key


def test_tonics_are_normalised() -> None:
    assert Key("f#", MAJOR).tonic == "F#"
    assert Key("BB", MAJOR).tonic == "Bb"


@pytest.mark.parametrize(("text", "tonic"), [("F#", "F#"), (" bb ", "Bb"), ("c", "C")])
def test_a_tonic_alone_is_read(text: str, tonic: str) -> None:
    assert parse_tonic(text) == tonic


@pytest.mark.parametrize("text", ["H", "Fb", "F# minor", "Am", ""])
def test_only_a_tonic_is_read_as_one(text: str) -> None:
    with pytest.raises(ValueError, match="unknown tonic"):
        parse_tonic(text)


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("H minor", r"unknown tonic 'H'; choose one of: C, C#, Db, D, .* Bb, B"),
        ("Fb major", r"unknown tonic 'Fb'"),
        ("C lydian", r"unknown scale 'lydian'; choose one of: major, minor, harmonic minor,"),
        ("C lydian", r"major pentatonic, blues$"),
        ("C", r"give a scale after the tonic in 'C': major, minor"),
        ("", "is not a key"),
        ("#3 minor", "is not a key"),
    ],
)
def test_bad_keys_list_the_valid_choices(text: str, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        Key.parse(text)


def test_parsers_refuse_what_is_not_text() -> None:
    with pytest.raises(TypeError, match="a note name must be a str"):
        parse_pitch(60)  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="a key must be a str"):
        Key.parse(None)  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="a tonic must be a str"):
        parse_tonic(1)  # type: ignore[arg-type]


def test_keys_refuse_wrong_types() -> None:
    with pytest.raises(TypeError, match="tonic must be a str"):
        Key(0, MAJOR)  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="scale must be a Scale"):
        Key("C", "major")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="unknown tonic"):
        Key("X", MAJOR)


# Degrees and pitches


@pytest.mark.parametrize(
    ("key", "degree", "octave", "pitch"),
    [
        ("C major", 0, 3, 60),
        ("C major", 2, 3, 64),
        ("C major", 7, 3, 72),
        ("C major", 14, 3, 84),
        ("C major", -1, 3, 59),
        ("C major", -7, 3, 48),
        ("A minor", 0, 3, 69),
        ("A minor", 2, 2, 60),
        ("A minor pentatonic", 5, 3, 81),
        ("A minor pentatonic", -1, 3, 67),
        ("F# blues", 3, 3, 72),
        ("C major", 0, -2, 0),
        ("C major", 4, 8, 127),
        ("B major", -1, -2, 10),
    ],
)
def test_degrees_map_to_pitches_across_octaves(
    key: str, degree: int, octave: int, pitch: int
) -> None:
    assert Key.parse(key).pitch(degree, octave) == pitch


@pytest.mark.parametrize(("degree", "octave"), [(5, 8), (-1, -2), (0, 9), (100, 3)])
def test_degrees_beyond_the_midi_range_are_refused(degree: int, octave: int) -> None:
    with pytest.raises(ValueError, match="outside the MIDI range"):
        Key.parse("C major").pitch(degree, octave)


@pytest.mark.parametrize(
    ("degree", "octave", "message"),
    [
        (0, 3.5, "octave must be an int"),
        (0.0, 3, "degree must be an int"),
        (True, 3, "degree must be an int"),
        (0, False, "octave must be an int"),
        (1.5, 3, "degree must be an int"),
    ],
)
def test_degrees_and_octaves_must_be_ints(degree: int, octave: int, message: str) -> None:
    with pytest.raises(TypeError, match=message):
        Key.parse("C major").pitch(degree, octave)


def test_degree_of_finds_the_scale_degree_in_any_octave() -> None:
    c_major = Key.parse("C major")

    assert [c_major.degree_of(p) for p in (60, 64, 67, 71, 72, 0, 127)] == [0, 2, 4, 6, 0, 0, 4]
    assert Key.parse("A minor pentatonic").degree_of(72) == 1
    with pytest.raises(ValueError, match="C#3 is not in C major"):
        c_major.degree_of(61)


@pytest.mark.parametrize("key", ALL_KEYS, ids=str)
def test_degree_and_pitch_agree_in_every_key(key: Key) -> None:
    for degree in range(-7, 15):
        assert key.degree_of(key.pitch(degree)) == degree % len(key.scale)


def test_pitches_in_a_range() -> None:
    assert Key.parse("C major").pitches(60, 72) == [60, 62, 64, 65, 67, 69, 71, 72]
    assert Key.parse("A minor pentatonic").pitches(57, 69) == [57, 60, 62, 64, 67, 69]
    assert Key.parse("C major").pitches(61, 61) == []


@pytest.mark.parametrize("key", ALL_KEYS, ids=str)
def test_pitches_cover_the_whole_midi_range(key: Key) -> None:
    pitches = key.pitches(LOWEST_PITCH, HIGHEST_PITCH)

    assert pitches == [p for p in ALL_PITCHES if p % 12 in key.pitch_classes]
    assert pitches[0] < 12
    assert pitches[-1] > HIGHEST_PITCH - 12


@pytest.mark.parametrize(
    ("low", "high", "error"),
    [(70, 60, ValueError), (-1, 10, ValueError), (0, 128, ValueError), (0.0, 10, TypeError)],
)
def test_pitches_refuse_bad_ranges(low: int, high: int, error: type[Exception]) -> None:
    with pytest.raises(error):
        Key.parse("C major").pitches(low, high)


@pytest.mark.parametrize(
    ("key", "pitch", "nearest"),
    [
        ("C major", 60, 60),
        ("C major", 61, 60),
        ("C major", 66, 65),
        ("C major pentatonic", 65, 64),
        ("C major pentatonic", 66, 67),
        ("F# major pentatonic", 127, 126),
        ("F# major pentatonic", 0, 1),
        ("C major", 127, 127),
    ],
)
def test_nearest_scale_note(key: str, pitch: int, nearest: int) -> None:
    assert Key.parse(key).nearest(pitch) == nearest


@pytest.mark.parametrize("key", ALL_KEYS, ids=str)
def test_nearest_is_in_key_and_as_close_as_any(key: Key) -> None:
    in_key = key.pitches(LOWEST_PITCH, HIGHEST_PITCH)
    for pitch in ALL_PITCHES:
        nearest = key.nearest(pitch)
        assert nearest in key
        assert abs(nearest - pitch) == min(abs(p - pitch) for p in in_key)


def test_contains() -> None:
    c_major = Key.parse("C major")

    assert 60 in c_major
    assert 61 not in c_major
    assert "C3" not in c_major
    assert 0 in c_major
    assert 127 in c_major


@pytest.mark.parametrize("value", [-1, -12, 128, 132, True, False, 60.0, None])
def test_contains_refuses_what_is_not_a_midi_pitch(value: object) -> None:
    # -1 and 132 reduce to B and C, and True is the int 1, which is C# in C# major.
    assert value not in Key.parse("C major")
    assert value not in Key.parse("C# major")


# Chords


@pytest.mark.parametrize(
    ("text", "chord", "pitch_classes"),
    [
        ("F#m", Chord("F#", MINOR_CHORD), (6, 9, 1)),
        ("D", Chord("D", MAJOR_CHORD), (2, 6, 9)),
        ("Bbmaj7", Chord("Bb", MAJOR_SEVENTH), (10, 2, 5, 9)),
        ("C#7", Chord("C#", DOMINANT_SEVENTH), (1, 5, 8, 11)),
        ("Am7", Chord("A", MINOR_SEVENTH), (9, 0, 4, 7)),
        ("Bdim", Chord("B", DIMINISHED_CHORD), (11, 2, 5)),
        ("Bm7b5", Chord("B", HALF_DIMINISHED_SEVENTH), (11, 2, 5, 9)),
        ("G#dim7", Chord("G#", DIMINISHED_SEVENTH), (8, 11, 2, 5)),
        ("Caug", Chord("C", AUGMENTED_CHORD), (0, 4, 8)),
        ("Dsus2", Chord("D", SUSPENDED_SECOND), (2, 4, 9)),
        ("Esus4", Chord("E", SUSPENDED_FOURTH), (4, 9, 11)),
        (" ebm ", Chord("Eb", MINOR_CHORD), (3, 6, 10)),  # any case, as tonics are
        ("CM", Chord("C", MAJOR_CHORD), (0, 4, 7)),
        ("Cmin", Chord("C", MINOR_CHORD), (0, 3, 7)),
        ("C°", Chord("C", DIMINISHED_CHORD), (0, 3, 6)),
        ("C+", Chord("C", AUGMENTED_CHORD), (0, 4, 8)),
        ("CΔ7", Chord("C", MAJOR_SEVENTH), (0, 4, 7, 11)),
        ("Cø", Chord("C", HALF_DIMINISHED_SEVENTH), (0, 3, 6, 10)),
        ("Csus", Chord("C", SUSPENDED_FOURTH), (0, 5, 7)),
    ],
)
def test_chord_names(text: str, chord: Chord, pitch_classes: tuple[int, ...]) -> None:
    assert Chord.parse(text) == chord
    assert parse_chord(text) == chord
    assert chord.pitch_classes == pitch_classes


@pytest.mark.parametrize("quality", CHORD_QUALITIES, ids=lambda quality: quality.name)
def test_a_chord_reads_back_from_its_name(quality: ChordQuality) -> None:
    for tonic in TONICS:
        chord = Chord(tonic, quality)

        assert Chord.parse(str(chord)) == chord
        assert len(chord.pitch_classes) == len(quality.intervals)


def test_a_chord_can_have_a_root_no_key_starts_on() -> None:
    chord = Chord("E#", MAJOR_CHORD)  # the VII of F# minor

    assert str(chord) == "E#"
    assert chord.pitch_classes == (5, 9, 0)
    assert Chord("Fbb", MINOR_CHORD).pitch_classes == (3, 6, 10)


@pytest.mark.parametrize("text", ["H", "F#q", "Xm", "", "F#m7#9"])
def test_unknown_chord_names_are_refused(text: str) -> None:
    with pytest.raises(ValueError, match="is not a chord name such as F#m, D or Bbmaj7"):
        Chord.parse(text)


@pytest.mark.parametrize(
    ("root", "quality", "error", "message"),
    [
        ("H", MINOR_CHORD, ValueError, "a chord's root must be a note such as F# or Bb"),
        ("f#", MINOR_CHORD, ValueError, "a chord's root must be a note"),
        ("F###", MINOR_CHORD, ValueError, "a chord's root must be a note"),
        (6, MINOR_CHORD, ValueError, "a chord's root must be a note"),
        ("F#", "m", TypeError, "quality must be a ChordQuality"),
    ],
)
def test_bad_chords_are_refused(
    root: object, quality: object, error: type[Exception], message: str
) -> None:
    with pytest.raises(error, match=message):
        Chord(root, quality)  # type: ignore[arg-type]  # deliberately wrong types


@pytest.mark.parametrize(
    ("text", "numeral"),
    [
        ("i", Numeral(0, 0, MINOR_CHORD)),
        ("VI", Numeral(5, 0, MAJOR_CHORD)),
        ("bVII", Numeral(6, -1, MAJOR_CHORD)),
        ("#iv", Numeral(3, 1, MINOR_CHORD)),
        ("V7", Numeral(4, 0, DOMINANT_SEVENTH)),
        ("ii7", Numeral(1, 0, MINOR_SEVENTH)),
        ("Imaj7", Numeral(0, 0, MAJOR_SEVENTH)),
        ("vii°", Numeral(6, 0, DIMINISHED_CHORD)),
        ("viio", Numeral(6, 0, DIMINISHED_CHORD)),
        ("iiø7", Numeral(1, 0, HALF_DIMINISHED_SEVENTH)),
        ("vii°7", Numeral(6, 0, DIMINISHED_SEVENTH)),
        ("III+", Numeral(2, 0, AUGMENTED_CHORD)),
        ("IVsus2", Numeral(3, 0, SUSPENDED_SECOND)),
        (" iv ", Numeral(3, 0, MINOR_CHORD)),
    ],
)
def test_numerals(text: str, numeral: Numeral) -> None:
    assert Numeral.parse(text) == numeral
    assert parse_chord(text) == numeral


@pytest.mark.parametrize("quality", CHORD_QUALITIES, ids=lambda quality: quality.name)
def test_a_numeral_reads_back_from_how_it_is_written(quality: ChordQuality) -> None:
    for degree in range(7):
        for shift in (-1, 0, 1):
            numeral = Numeral(degree, shift, quality)

            assert Numeral.parse(str(numeral)) == numeral


@pytest.mark.parametrize(
    ("numeral", "written"),
    [
        (Numeral(0, 0, MINOR_CHORD), "i"),
        (Numeral(6, -1, DOMINANT_SEVENTH), "bVII7"),
        (Numeral(6, 0, DIMINISHED_CHORD), "vii°"),
        (Numeral(1, 0, HALF_DIMINISHED_SEVENTH), "iiø7"),
        (Numeral(3, 1, MAJOR_SEVENTH), "#IVmaj7"),
    ],
)
def test_how_a_numeral_is_written(numeral: Numeral, written: str) -> None:
    assert str(numeral) == written


@pytest.mark.parametrize("text", ["VIII", "iV", "Q", "bb", "VIq", "V9"])
def test_unknown_numerals_are_refused(text: str) -> None:
    with pytest.raises(ValueError, match="is not a chord name such as F#m"):
        Numeral.parse(text)


@pytest.mark.parametrize(
    ("degree", "shift", "quality", "error", "message"),
    [
        (7, 0, MINOR_CHORD, ValueError, "degree must be from 0 .I. to 6 .VII., not 7"),
        (-1, 0, MINOR_CHORD, ValueError, "degree must be from 0"),
        (0, 2, MINOR_CHORD, ValueError, "shift must be -1 .flat., 0 or 1 .sharp., not 2"),
        (0.0, 0, MINOR_CHORD, TypeError, "degree must be an int"),
        (0, True, MINOR_CHORD, TypeError, "shift must be an int"),
        (0, 0, None, TypeError, "quality must be a ChordQuality"),
    ],
)
def test_bad_numerals_are_refused(
    degree: object, shift: object, quality: object, error: type[Exception], message: str
) -> None:
    with pytest.raises(error, match=message):
        Numeral(degree, shift, quality)  # type: ignore[arg-type]  # deliberately wrong types


@pytest.mark.parametrize(
    ("key", "progression", "chords"),
    [
        ("F# minor", "i VI III VII", "F#m D A E"),
        ("F# harmonic minor", "i VI III VII", "F#m D A E"),
        ("F# phrygian", "i bII VI", "F#m G D"),
        ("F# minor pentatonic", "i iv v", "F#m Bm C#m"),
        ("A harmonic minor", "i iv V7", "Am Dm E7"),
        ("C major", "I V vi IV", "C G Am F"),
        ("C major pentatonic", "I V vi IV", "C G Am F"),
        ("D dorian", "i IV", "Dm G"),  # dorian counts from natural minor too
        ("C# minor", "#vii°7", "B#dim7"),
        ("Bb major", "ii7 V7 Imaj7", "Cm7 F7 Bbmaj7"),
        ("Eb minor", "i bVII", "Ebm Db"),
        ("F# minor", "i bVI bIII bVII", "F#m D A E"),  # the flats the key already has
        ("F# minor", "#vi #III", "D#m A#"),  # sharps raise them
        ("F# minor", "bII bv", "G Cm"),  # other flats lower
        ("C major", "bVI bIII bVII", "Ab Eb Bb"),
        ("F# major", "vii°", "E#dim"),
        ("D# major", "I III #II", "D# F## E##"),  # two sharps are kept
        ("D# major", "#III #vii°", "G# D#dim"),  # F### and C### by their letters
        ("G# major", "#VII7", "G#7"),
        ("A# major pentatonic", "#III #VI #VII", "D# G# A#"),
        ("C major", "F#m", "F#m"),  # a name is the same chord in any key
    ],
)
def test_numerals_name_chords_in_a_key(key: str, progression: str, chords: str) -> None:
    in_key = [chord.in_key(Key.parse(key)) for chord in parse_progression(progression)]

    assert " ".join(map(str, in_key)) == chords


@pytest.mark.parametrize("scale", SCALES, ids=lambda scale: scale.name)
@pytest.mark.parametrize("tonic", TONICS)
def test_a_sharp_or_flat_moves_any_numerals_root_a_semitone(tonic: str, scale: Scale) -> None:
    key = Key(tonic, scale)
    for degree in range(7):
        flat, plain, sharp = (
            Numeral(degree, shift, MAJOR_CHORD).in_key(key).pitch_classes[0] for shift in (-1, 0, 1)
        )
        assert (sharp - plain) % 12 == 1
        # A minor key's third, sixth and seventh are flat already.
        assert (plain - flat) % 12 in ({0, 1} if degree in {2, 5, 6} else {1})


@pytest.mark.parametrize(
    "text",
    ["i VI III VII", "i, VI, III, VII", "i - VI - III - VII", "i | VI | III | VII",
     "i \u2013 VI \u2013 III \u2013 VII", "  i   VI,III|VII  "],
)  # fmt: skip
def test_a_progression_can_be_written_apart_by_spaces_commas_bars_or_dashes(text: str) -> None:
    assert parse_progression(text) == (
        Numeral(0, 0, MINOR_CHORD),
        Numeral(5, 0, MAJOR_CHORD),
        Numeral(2, 0, MAJOR_CHORD),
        Numeral(6, 0, MAJOR_CHORD),
    )


def test_a_progression_can_mix_names_and_numerals() -> None:
    assert parse_progression("F#m VI A bVII7") == (
        Chord("F#", MINOR_CHORD),
        Numeral(5, 0, MAJOR_CHORD),
        Chord("A", MAJOR_CHORD),
        Numeral(6, -1, DOMINANT_SEVENTH),
    )


@pytest.mark.parametrize(
    ("text", "error", "message"),
    [
        ("", ValueError, "a progression needs at least one chord"),
        (" , | ", ValueError, "a progression needs at least one chord"),
        ("i VI Q", ValueError, "'Q' is not a chord name such as F#m"),
        (["i", "VI"], TypeError, "a progression must be a str"),
    ],
)
def test_bad_progressions_are_refused(text: object, error: type[Exception], message: str) -> None:
    with pytest.raises(error, match=message):
        parse_progression(text)  # type: ignore[arg-type]  # deliberately wrong types


@pytest.mark.parametrize("parse", [Chord.parse, Numeral.parse, parse_chord])
def test_chords_must_be_read_from_text(parse: Callable[[str], object]) -> None:
    with pytest.raises(TypeError, match="must be a str"):
        parse(6)  # type: ignore[arg-type]  # deliberately the wrong type
