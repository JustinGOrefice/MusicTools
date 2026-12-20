import itertools

import pytest

from musictools.theory import (
    BLUES,
    DORIAN,
    HARMONIC_MINOR,
    HIGHEST_PITCH,
    LOWEST_PITCH,
    MAJOR,
    MAJOR_PENTATONIC,
    MINOR_PENTATONIC,
    NATURAL_MINOR,
    PHRYGIAN,
    SCALES,
    TONICS,
    Key,
    Scale,
    parse_pitch,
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
