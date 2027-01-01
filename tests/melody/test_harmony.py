from fractions import Fraction

import pytest

from musictools.drums import Style
from musictools.melody import (
    BEATS_PER_BAR,
    MELODY_STYLES,
    MotifSettings,
    chord_homes,
    chord_tones,
    chords_by_bar,
    fit_to_chords,
    generate_melody,
    generate_phrase,
    progression_in_key,
    strong_beats,
)
from musictools.midi import Clip, Note
from musictools.theory import Chord, Key, Numeral, parse_progression

F = Fraction
F_SHARP_MINOR = Key.parse("F# minor")
C_MAJOR = Key.parse("C major")
PROGRESSIONS = ["i VI III VII", "i iv", "i VI iv V", "F#m Bm C#m D", "i bII", "i"]
TIMING = F(1, 24)  # the loosest a style's feel moves a note: lo-fi's, 1/48 either way


def tones(key: Key, chords: str | tuple[Chord, ...], bars: int) -> list[frozenset[int]]:
    """Each bar's chord tones, for a progression in `key`."""
    return [
        chord_tones(chord, key) for chord in chords_by_bar(progression_in_key(chords, key), bars)
    ]


# Chord tones


@pytest.mark.parametrize(
    ("chord", "key", "in_key"),
    [
        ("F#m", "F# minor", {6, 9, 1}),
        ("C#7", "F# minor", {1, 8, 11}),  # C# E# G# B: E# is not in F# minor
        ("E", "F# harmonic minor", {8, 11}),  # E G# B: E is not in harmonic minor
        ("C", "F# minor", {4}),
        ("Bbmaj7", "C major", {2, 5, 9}),
    ],
)
def test_chord_tones_are_the_chords_notes_the_key_has(
    chord: str, key: str, in_key: set[int]
) -> None:
    assert chord_tones(Chord.parse(chord), Key.parse(key)) == in_key


@pytest.mark.parametrize(
    ("chord", "key", "homes"),
    [
        ("F#m", "F# minor", {6, 1}),
        ("E7", "F# minor", {4, 11}),
        ("E", "F# harmonic minor", {11}),  # the fifth, as the root is not in the key
        ("C", "F# minor", {4}),  # neither root nor fifth is: any note of the chord
        ("Bdim", "C major", {11, 5}),
    ],
)
def test_a_chords_homes_are_its_root_and_fifth(chord: str, key: str, homes: set[int]) -> None:
    assert chord_homes(Chord.parse(chord), Key.parse(key)) == homes


# Progressions


def test_a_progression_is_read_from_text_or_taken_as_chords() -> None:
    from_text = progression_in_key("i VI III VII", F_SHARP_MINOR)

    assert " ".join(map(str, from_text)) == "F#m D A E"
    assert progression_in_key(parse_progression("i VI III VII"), F_SHARP_MINOR) == from_text
    assert progression_in_key([Chord.parse("F#m"), Numeral.parse("VI")], F_SHARP_MINOR) == (
        Chord.parse("F#m"),
        Chord.parse("D"),
    )


@pytest.mark.parametrize(
    ("chords", "key", "error", "message"),
    [
        ("", F_SHARP_MINOR, ValueError, "a progression needs at least one chord"),
        ((), F_SHARP_MINOR, ValueError, "a progression needs at least one chord"),
        ("i Q", F_SHARP_MINOR, ValueError, "'Q' is not a chord name"),
        (["F#m"], F_SHARP_MINOR, TypeError, "a progression holds Chord and Numeral values"),
        ("C", Key.parse("F# major pentatonic"), ValueError,
         "C has none of the notes of F# major pentatonic to play over it"),
    ],
)  # fmt: skip
def test_bad_progressions_are_refused(
    chords: object, key: Key, error: type[Exception], message: str
) -> None:
    with pytest.raises(error, match=message):
        progression_in_key(chords, key)  # type: ignore[arg-type]  # deliberately wrong types


@pytest.mark.parametrize(
    ("progression", "bars", "by_bar"),
    [
        ("F#m D A E", 4, "F#m D A E"),
        ("F#m D A E", 8, "F#m D A E F#m D A E"),
        ("F#m D", 4, "F#m D F#m D"),
        ("F#m D A", 4, "F#m D A F#m"),
        ("F#m", 8, "F#m F#m F#m F#m F#m F#m F#m F#m"),
    ],
)
def test_a_progression_plays_from_the_start_again_until_the_bars_end(
    progression: str, bars: int, by_bar: str
) -> None:
    chords = progression_in_key(progression, F_SHARP_MINOR)

    assert " ".join(map(str, chords_by_bar(chords, bars))) == by_bar


@pytest.mark.parametrize(
    ("progression", "bars", "message"),
    [
        ("i VI III VII iv", 4, "5 chords do not fit in 4 bars, at one chord a bar"),
        ("i VI", 1, "2 chords do not fit in 1 bar, at one chord a bar"),
    ],
)
def test_more_chords_than_bars_are_refused(progression: str, bars: int, message: str) -> None:
    chords = progression_in_key(progression, F_SHARP_MINOR)
    with pytest.raises(ValueError, match=message):
        chords_by_bar(chords, bars)


# Fitting notes to the chords


@pytest.mark.parametrize(
    ("start", "duration", "beats"),
    [
        (0, 1, [0]),
        (F(1, 2), 1, []),
        (1, 1, []),  # it ends as beat 3 starts
        (1, F(5, 4), [2]),
        (2, F(1, 4), [2]),
        (3, 6, [4, 6, 8]),
        (F(31, 2), F(1, 2), []),
    ],
)
def test_strong_beats_are_the_beats_1_and_3_a_note_sounds_on(
    start: Fraction, duration: Fraction, beats: list[int]
) -> None:
    assert list(strong_beats(Note(60, start, duration))) == beats


C_THEN_F = [frozenset({0, 4, 7}), frozenset({5, 9, 0})]  # C major, then F major
C_TO_C5 = C_MAJOR.pitches(60, 84)


def test_notes_on_beats_1_and_3_move_to_the_nearest_chord_tone() -> None:
    notes = [Note(62, 0, 1), Note(65, 2, 1), Note(71, 4, 1), Note(64, 6, 1)]

    assert [note.pitch for note in fit_to_chords(notes, C_THEN_F, C_TO_C5)] == [
        60,  # D3 to C3, the lower of C3 and E3
        64,  # F3 to E3
        72,  # B3 to C4, in bar 2 over F
        65,  # E3 to F3
    ]


def test_notes_off_beats_1_and_3_keep_their_pitch() -> None:
    notes = [Note(62, F(1, 2), F(1, 2)), Note(65, 1, 1), Note(71, F(5, 2), F(3, 2))]

    assert fit_to_chords(notes, C_THEN_F, C_TO_C5) == notes


def test_a_fitted_note_keeps_its_time_and_velocity() -> None:
    (fitted,) = fit_to_chords([Note(62, 2, F(3, 2), 77)], C_THEN_F, C_TO_C5)

    assert fitted == Note(60, 2, F(3, 2), 77)


def test_a_note_held_over_two_chords_takes_a_note_they_share() -> None:
    (fitted,) = fit_to_chords([Note(65, 2, 3)], C_THEN_F, C_TO_C5)  # F3 over beats 3 and 5

    assert fitted.pitch == 60  # C is in C major and F major


def test_a_note_held_over_chords_that_share_none_takes_one_of_the_first() -> None:
    c_then_d = [frozenset({0, 4, 7}), frozenset({2, 5, 9})]  # C major, then D minor
    (fitted,) = fit_to_chords([Note(65, 2, 3)], c_then_d, C_TO_C5)

    assert fitted.pitch == 64  # F3 to E3, of C major


def test_a_note_moves_only_within_reach() -> None:
    (fitted,) = fit_to_chords([Note(62, 0, 1)], C_THEN_F, C_MAJOR.pitches(62, 72))

    assert fitted.pitch == 64  # C3 is out of reach


# Melodies over chords: the issue's measure


def strong_beat_hits(
    clip: Clip, by_bar: list[frozenset[int]], timing: Fraction
) -> list[list[bool]]:
    """For each bar, whether the note sounding on each of its beats 1 and 3 is a tone of
    its chord, allowing for notes the feel moved by up to `timing`."""
    bars: list[list[bool]] = [[] for _ in by_bar]
    for beat in range(0, len(by_bar) * BEATS_PER_BAR, 2):
        sounding = [n for n in clip.notes if n.start - timing <= beat < n.end - timing]
        if sounding:
            bar = beat // BEATS_PER_BAR
            bars[bar].append(sounding[-1].pitch % 12 in by_bar[bar])
    return bars


@pytest.mark.parametrize("bars", [4, 8])
@pytest.mark.parametrize("style", [None, *MELODY_STYLES], ids=lambda style: str(style or "none"))
def test_beats_1_and_3_are_chord_tones_in_the_large_majority_of_bars(
    style: Style | None, bars: int
) -> None:
    whole_bars = []
    for progression in PROGRESSIONS:
        for seed in range(40):
            key = F_SHARP_MINOR if style is None else "F#"
            melody = generate_melody(style, key, seed, bars=bars, chords=progression)
            by_bar = tones(melody.key, melody.chords, bars)
            whole_bars += [all(bar) for bar in strong_beat_hits(melody.clip, by_bar, TIMING) if bar]

    # 96% to 100%, the least for West Coast's long notes in 8 bars; about 55% without fitting
    assert sum(whole_bars) / len(whole_bars) > 0.95


@pytest.mark.parametrize("progression", PROGRESSIONS)
def test_without_a_feel_every_note_on_beats_1_and_3_fits_its_chords(progression: str) -> None:
    settings = MotifSettings(density=0.6, syncopation=0.7, staccato=0)  # long, pushed notes
    for bars in (4, 8):
        by_bar = tones(F_SHARP_MINOR, progression, bars)
        for seed in range(40):
            clip = generate_phrase(
                F_SHARP_MINOR, seed, bars=bars, settings=settings, chords=progression
            )
            for note in clip.notes:
                under = [by_bar[beat // BEATS_PER_BAR] for beat in strong_beats(note)]
                if under:
                    assert note.pitch % 12 in (frozenset.intersection(*under) or under[0])
