from dataclasses import replace
from fractions import Fraction
from itertools import pairwise
from random import Random

import pytest

from musictools.melody import (
    Form,
    Grid,
    MotifSettings,
    chord_tones,
    chords_by_bar,
    generate_motif,
    generate_phrase,
    home_pitch_classes,
    onsets,
    progression_in_key,
    strong_beats,
)
from musictools.melody.phrase import (
    VARIATION_ROOM,
    Section,
    _add,
    _add_at,
    _candidates,
    _Context,
    _drop,
    _held_over,
    _move,
    _new_ending,
    _octave,
    _resolve,
    _shift,
    build_phrase,
)
from musictools.midi import Clip, Note, midi_bytes
from musictools.theory import SCALES, Chord, Key, parse_progression

F = Fraction
SEEDS = range(100)
C_MAJOR = Key.parse("C major")
F_SHARP_MINOR = Key.parse("F# minor")
KEYS = [Key(tonic, scale) for tonic in ("F#", "Bb") for scale in SCALES]
JERSEY_CLUB = (0, F(1, 2), 1, F(3, 2), 2, F(11, 4))  # where its stabs start in each bar

SETTINGS = {
    "default": MotifSettings(),
    "triplets": MotifSettings(grid=Grid.TRIPLET, syncopation=0.7, leaps=0.4, largest_leap=12),
    "half-time triplets": MotifSettings(grid=Grid.QUARTER_TRIPLET, density=0.6, leaps=0.4),
    "8ths": MotifSettings(grid=Grid.EIGHTH, arpeggio=0.5, staccato=0.5),
    "busy and arpeggiated": MotifSettings(density=0.9, arpeggio=0.6, span=7),
    "sparse and wide": MotifSettings(density=0.1, octave=5, span=24, staccato=1),
    "legato": MotifSettings(grid=Grid.EIGHTH, density=0.25, staccato=0, legato=True),
    "with the kicks": MotifSettings(density=0.5, repeats=0.4, staccato=0.8, starts_on=JERSEY_CLUB),
}


def sections(clip: Clip) -> list[Section]:
    """The phrase's four sections, each timed from its own start, as they were made: a
    note held over into the next section is cut at the end of its own."""
    length = clip.length / 4
    return [
        tuple(
            Note(
                note.pitch,
                note.start - index * length,
                min(note.end, (index + 1) * length) - note.start,
                note.velocity,
            )
            for note in clip.notes
            if index * length <= note.start < (index + 1) * length
        )
        for index in range(4)
    ]


def reach(key: Key, settings: MotifSettings) -> tuple[int, int]:
    low, high = settings.pitch_range(key)
    return low - VARIATION_ROOM, high + VARIATION_ROOM


def context(key: Key = C_MAJOR, settings: MotifSettings | None = None) -> _Context:
    """The context a one-bar section in C major is varied in: C2 to C5 by default."""
    settings = settings or MotifSettings()
    low, high = reach(key, settings)
    pitches = tuple(key.pitches(low, high))
    return _Context(key, settings, pitches, F(4), home_pitch_classes(key), None)


def test_forms_name_their_four_sections() -> None:
    assert Form.AAAB.sections == ("A", "A", "A", "B")
    assert Form.ABAB.sections == ("A", "B", "A", "B")
    assert Form.AA1AA2.sections == ("A", "A'", "A", "A''")
    assert Form("AA'AA''") is Form.AA1AA2


@pytest.mark.parametrize("bars", [4, 8])
@pytest.mark.parametrize("form", list(Form))
@pytest.mark.parametrize("key", KEYS, ids=str)
def test_a_phrase_is_its_length_in_its_key_and_one_note_at_a_time(
    key: Key, form: Form, bars: int
) -> None:
    low, high = reach(key, MotifSettings())
    for seed in range(25):
        clip = generate_phrase(key, seed, bars=bars, form=form)

        assert clip.length == 4 * bars
        assert clip.time_signature == (4, 4)
        assert all(note.pitch in key and low <= note.pitch <= high for note in clip.notes)
        assert all(a.end <= b.start for a, b in pairwise(clip.notes))
        assert all(0 <= note.start < note.end <= clip.length for note in clip.notes)


@pytest.mark.parametrize("settings", SETTINGS.values(), ids=SETTINGS.keys())
@pytest.mark.parametrize("form", list(Form))
def test_settings_keep_a_phrase_in_its_key_and_its_length(
    settings: MotifSettings, form: Form
) -> None:
    low, high = reach(F_SHARP_MINOR, settings)
    for bars in (4, 8):
        for seed in SEEDS:
            clip = generate_phrase(F_SHARP_MINOR, seed, bars=bars, form=form, settings=settings)

            assert all(note.pitch in F_SHARP_MINOR for note in clip.notes)
            assert all(low <= note.pitch <= high for note in clip.notes)
            assert all(a.end <= b.start for a, b in pairwise(clip.notes))
            assert clip.notes[-1].end <= clip.length == 4 * bars


@pytest.mark.parametrize("settings", SETTINGS.values(), ids=SETTINGS.keys())
@pytest.mark.parametrize("bars", [4, 8])
def test_each_form_repeats_as_it_names(settings: MotifSettings, bars: int) -> None:
    for seed in SEEDS:
        a, a_, a2, b = sections(
            generate_phrase(F_SHARP_MINOR, seed, bars=bars, form=Form.AAAB, settings=settings)
        )
        assert a == a_ == a2 != b

        a, b, a2, b2 = sections(
            generate_phrase(F_SHARP_MINOR, seed, bars=bars, form=Form.ABAB, settings=settings)
        )
        assert a == a2 != b == b2

        a, varied, a2, varied2 = sections(
            generate_phrase(F_SHARP_MINOR, seed, bars=bars, form=Form.AA1AA2, settings=settings)
        )
        assert a == a2
        assert len({a, varied, varied2}) == 3


@pytest.mark.parametrize("settings", SETTINGS.values(), ids=SETTINGS.keys())
@pytest.mark.parametrize("form", list(Form))
def test_the_last_bar_ends_on_the_tonic_or_fifth(settings: MotifSettings, form: Form) -> None:
    for key in (F_SHARP_MINOR, Key.parse("Eb minor pentatonic")):
        for bars in (4, 8):
            for seed in SEEDS:
                clip = generate_phrase(key, seed, bars=bars, form=form, settings=settings)
                last = clip.notes[-1]

                assert last.start >= clip.length - 4
                assert last.pitch % 12 in home_pitch_classes(key)


@pytest.mark.parametrize(("bars", "motif_bars"), [(4, 1), (8, 2)])
def test_a_is_the_motif_the_same_seed_makes(bars: int, motif_bars: int) -> None:
    settings = MotifSettings(bars=2 if motif_bars == 1 else 1)  # the phrase sets the bars
    for seed in range(20):
        a = sections(generate_phrase(F_SHARP_MINOR, seed, bars=bars, settings=settings))[0]
        motif = generate_motif(F_SHARP_MINOR, seed, replace(settings, bars=motif_bars))

        assert a == motif.notes


def test_the_same_seed_gives_the_same_phrase() -> None:
    for seed in range(20):
        first = generate_phrase(F_SHARP_MINOR, seed, bars=8, form=Form.AA1AA2)
        again = generate_phrase(F_SHARP_MINOR, seed, bars=8, form=Form.AA1AA2)

        assert first == again
        assert midi_bytes(first) == midi_bytes(again)
    phrases = {generate_phrase(F_SHARP_MINOR, seed).notes for seed in SEEDS}
    assert len(phrases) == len(SEEDS)


@pytest.mark.parametrize(
    ("key", "home"),
    [("C major", {0, 7}), ("F# minor", {6, 1}), ("A minor pentatonic", {9, 4}),
     ("E blues", {4, 11})],
)  # fmt: skip
def test_home_is_the_tonic_and_fifth(key: str, home: set[int]) -> None:
    assert home_pitch_classes(Key.parse(key)) == home


SECTION = (Note(60, 0, 1), Note(64, 1, F(1, 2)), Note(67, 2, 2))  # C3, E3 and G3, a bar


def pitches(section: Section) -> list[int]:
    return [note.pitch for note in section]


def test_a_shift_moves_every_note_by_scale_notes() -> None:
    assert pitches(_shift(SECTION, context(), 1) or ()) == [62, 65, 69]
    assert pitches(_shift(SECTION, context(), -2) or ()) == [57, 60, 64]
    assert _shift(SECTION, context(), 30) is None  # out of reach


def test_a_random_move_is_one_or_two_scale_notes() -> None:
    moved = {tuple(pitches(_move(SECTION, context(), Random(seed)) or ())) for seed in SEEDS}

    assert moved == {(57, 60, 64), (59, 62, 65), (62, 65, 69), (64, 67, 71)}


def test_an_octave_moves_every_note_twelve_semitones_either_way() -> None:
    moved = {tuple(pitches(_octave(SECTION, context(), Random(seed)) or ())) for seed in SEEDS}

    assert moved == {(72, 76, 79), (48, 52, 55)}


def test_an_octave_stays_in_reach() -> None:
    narrow = replace(context(), reach=tuple(C_MAJOR.pitches(48, 79)))
    high = (Note(72, 0, 1), Note(76, 1, 1))

    assert pitches(_octave(high, narrow, Random(1)) or ()) == [60, 64]
    narrower = replace(narrow, reach=tuple(C_MAJOR.pitches(55, 72)))
    assert _octave(SECTION, narrower, Random(1)) is None


def test_a_drop_leaves_one_note_out() -> None:
    for seed in range(20):
        dropped = _drop(SECTION, context(), Random(seed)) or ()

        assert len(dropped) == 2
        assert set(dropped) < set(SECTION)
    assert _drop(SECTION[:1], context(), Random(1)) is None


def test_an_added_note_is_a_step_from_the_one_before_and_cuts_it_short() -> None:
    added = _add_at(SECTION, context(), Random(1), F(3))

    assert [n.start for n in added] == [0, 1, 2, 3]
    assert added[2] == Note(67, 2, 1, SECTION[2].velocity)  # G3 now stops at beat 4
    assert added[3].pitch in {65, 69}  # F3 or A3
    assert added[3].end == 4


def test_an_added_note_before_the_first_steps_from_it() -> None:
    added = _add_at(SECTION[1:], context(), Random(1), F(1, 2))

    assert added[0].start == F(1, 2)
    assert added[0].end == 1
    assert added[0].pitch in {62, 65}  # a step from E3


def test_an_added_note_at_the_edge_of_the_reach_steps_inwards() -> None:
    ctx = context()
    lowest = (Note(ctx.reach[0], 0, 1),)
    added = {_add_at(lowest, ctx, Random(seed), F(1))[1].pitch for seed in range(20)}

    assert added == {ctx.reach[1]}


def test_an_added_note_needs_a_free_step() -> None:
    full = tuple(Note(60, F(k, 4), F(1, 4)) for k in range(16))

    assert _add(full, context(), Random(1)) is None
    added = _add(SECTION, context(), Random(1)) or ()
    assert len(added) == 4


def test_a_new_ending_keeps_the_first_half_and_replaces_the_second() -> None:
    for seed in SEEDS:
        ended = _new_ending(SECTION, context(), Random(seed), 3)
        first = [note for note in ended if note.start < 2]
        second = [note for note in ended if note.start >= 2]

        assert first == list(SECTION[:2])
        assert second
        assert all(note.pitch in C_MAJOR for note in second)
        assert all(a.end <= b.start for a, b in pairwise(ended))
        assert ended[-1].end <= 4


def test_a_new_ending_cuts_a_note_held_across_the_middle() -> None:
    held = (Note(60, 1, 2), Note(62, 3, 1))

    ended = _new_ending(held, context(), Random(1), 3)

    assert ended[0] == Note(60, 1, 1, held[0].velocity)


def test_a_new_ending_after_a_silent_first_half_starts_anywhere() -> None:
    late = (Note(67, 3, 1),)

    assert _new_ending(late, context(), Random(1), 3)


def test_resolving_moves_the_last_note_to_the_nearest_tonic_or_fifth() -> None:
    resolved = _resolve(SECTION, context(), Random(1))

    assert resolved[:2] == SECTION[:2]
    assert resolved[2] == SECTION[2]  # G3 is the fifth already
    on_a = (*SECTION[:2], Note(69, 2, 2))
    assert _resolve(on_a, context(), Random(1))[2].pitch == 67  # A3 to G3
    on_d = (*SECTION[:2], Note(62, 2, 2))
    assert _resolve(on_d, context(), Random(1))[2].pitch == 60  # D3 to C3, not G3


def test_resolving_a_silent_last_bar_adds_a_note_on_its_first_beat() -> None:
    ctx = replace(context(), length=F(8))
    held = (Note(64, 0, 1), Note(62, 2, 4))  # D3 held from beat 3 into the second bar

    resolved = _resolve(held, ctx, Random(1))

    assert resolved[1] == Note(62, 2, 2, held[1].velocity)
    assert resolved[2].start == 4
    assert resolved[2].duration == 4
    assert resolved[2].pitch == 60


def test_the_fallbacks_hold_shifts_and_added_notes_that_are_all_new() -> None:
    single = (Note(60, 0, 1),)

    options = list(_candidates("A''", single, context(), Random(1), 3))

    assert single not in options
    assert sum(len(option) == 2 for option in options) >= 15  # an added note on each step
    assert {option for option in options if len(option) == 1} >= {
        (Note(62, 0, 1),),
        (Note(59, 0, 1),),
        (Note(64, 0, 1),),
        (Note(57, 0, 1),),
        (Note(65, 0, 1),),
        (Note(55, 0, 1),),
    }


def test_the_fallbacks_leave_out_shifts_out_of_reach() -> None:
    ctx = context()
    lowest = (Note(ctx.reach[0], 0, 1),)

    options = list(_candidates("A'", lowest, ctx, Random(1), 1))

    assert all(note.pitch >= ctx.reach[0] for option in options for note in option)
    assert {(ctx.reach[1],), (ctx.reach[2],), (ctx.reach[3],)} <= {
        tuple(pitches(option)) for option in options
    }


def test_b_starts_with_a_new_ending() -> None:
    first = next(_candidates("B", SECTION, context(), Random(1), 3))

    assert list(first[:2]) == list(SECTION[:2])


@pytest.mark.parametrize(
    ("changes", "error", "message"),
    [
        ({"bars": 2}, ValueError, "a phrase must be 4 or 8 bars, not 2"),
        ({"bars": 16}, ValueError, "a phrase must be 4 or 8 bars"),
        ({"bars": 4.0}, TypeError, "bars must be an int"),
        ({"form": "AAAB"}, TypeError, "form must be a Form"),
        ({"key": "F# minor"}, TypeError, "key must be a Key"),
        ({"seed": 1.5}, TypeError, "seed must be an int"),
    ],
)
def test_bad_arguments_are_refused(
    changes: dict[str, object], error: type[Exception], message: str
) -> None:
    arguments: dict[str, object] = {"key": F_SHARP_MINOR, "seed": 1} | changes
    with pytest.raises(error, match=message):
        generate_phrase(**arguments)  # type: ignore[arg-type]  # deliberately wrong types


# Over chords


ENDINGS = [  # a progression, the bars it plays over, and the root and fifth of the last bar
    ("i VI III VII", 4, {4, 11}),  # E
    ("i VI III VII", 8, {4, 11}),
    ("i iv v", 4, {6, 1}),  # F#m, as the progression starts again in bar 4
    ("i iv v", 8, {11, 6}),  # Bm
    ("F#m D", 8, {2, 9}),  # D
    ("i", 4, {6, 1}),
]


@pytest.mark.parametrize("settings", SETTINGS.values(), ids=SETTINGS.keys())
@pytest.mark.parametrize("form", list(Form))
def test_over_chords_the_last_bar_ends_on_its_chords_root_or_fifth(
    settings: MotifSettings, form: Form
) -> None:
    for chords, bars, ends_on in ENDINGS:
        for seed in range(25):
            clip = generate_phrase(
                F_SHARP_MINOR, seed, bars=bars, form=form, settings=settings, chords=chords
            )
            last = clip.notes[-1]

            assert last.start >= clip.length - 4
            assert last.pitch % 12 in ends_on


def test_numerals_and_the_chords_they_name_make_the_same_phrase() -> None:
    for seed in range(20):
        numerals = generate_phrase(F_SHARP_MINOR, seed, chords="i VI III VII")

        assert numerals == generate_phrase(F_SHARP_MINOR, seed, chords="F#m D A E")
        assert numerals == generate_phrase(
            F_SHARP_MINOR, seed, chords=parse_progression("i VI III VII")
        )


def test_chords_change_the_notes_but_not_the_rhythm_of_the_motif() -> None:
    changed = 0
    for seed in range(20):
        plain = generate_phrase(F_SHARP_MINOR, seed)
        over = generate_phrase(F_SHARP_MINOR, seed, chords="iv V")
        a, a_over = sections(plain)[0], sections(over)[0]

        assert [(n.start, n.duration) for n in a] == [(n.start, n.duration) for n in a_over]
        changed += a != a_over
    assert changed > 10


@pytest.mark.parametrize(
    ("key", "chords", "message"),
    [
        ("F# minor", "i VI III VII iv", "5 chords do not fit in 4 bars"),
        ("F# minor pentatonic", "i Bb", "Bb has none of the notes of F# minor pentatonic"),
    ],
)
def test_chords_that_do_not_fit_are_refused(key: str, chords: str, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        generate_phrase(Key.parse(key), 1, chords=chords)


@pytest.mark.parametrize("chords", [3, 5])
def test_building_a_phrase_needs_a_chord_for_each_bar(chords: int) -> None:
    with pytest.raises(
        ValueError, match=f"a phrase of 4 bars needs a chord for each, not {chords}"
    ):
        build_phrase(
            Random(1), F_SHARP_MINOR, Form.AAAB, 4, MotifSettings(),
            chords=[Chord.parse("F#m")] * chords,
        )  # fmt: skip


# Legato


def test_legato_holds_a_note_that_ends_with_its_section_until_the_next_starts() -> None:
    notes = [Note(60, 0, 2), Note(62, 2, 2), Note(64, 5, 3), Note(65, 8, 1), Note(67, 10, 2)]

    assert _held_over(notes, F(4)) == [
        Note(60, 0, 2),  # ends inside its section
        Note(62, 2, 3),  # held over to E3, which starts after the bar line
        Note(64, 5, 3),  # F3 starts as it ends
        Note(65, 8, 1),  # a rest inside its section stays
        Note(67, 10, 2),  # the last note stays
    ]


@pytest.mark.parametrize(
    ("notes", "tones", "held"),
    [
        # F#m then E share no note: held from beat 3, F#3 could not fit both
        ((Note(66, 2, 2), Note(64, 6, 2)), ({6, 9, 1}, {4, 8, 11}), Note(66, 2, 2)),
        # pushed past beat 3, it sounds over E's beat 1 alone, and can fit it
        ((Note(66, 3, 1), Note(64, 6, 2)), ({6, 9, 1}, {4, 8, 11}), Note(66, 3, 3)),
        # F#m then D share F# and A
        ((Note(66, 2, 2), Note(62, 6, 2)), ({6, 9, 1}, {2, 6, 9}), Note(66, 2, 4)),
    ],
)
def test_over_chords_legato_holds_a_note_over_only_where_one_note_fits_them_all(
    notes: tuple[Note, Note], tones: tuple[set[int], set[int]], held: Note
) -> None:
    by_bar = [frozenset(chord) for chord in tones]

    assert _held_over(notes, F(4), by_bar) == [held, notes[1]]


@pytest.mark.parametrize("bars", [4, 8])
def test_legato_changes_only_the_notes_that_end_with_their_section(bars: int) -> None:
    settings = SETTINGS["legato"]
    held = 0
    for seed in SEEDS:
        plain = generate_phrase(
            F_SHARP_MINOR, seed, bars=bars, settings=replace(settings, legato=False)
        )
        tied = generate_phrase(F_SHARP_MINOR, seed, bars=bars, settings=settings)
        following = [*(note.start for note in plain.notes[1:]), None]
        length = plain.length / 4

        assert [(n.pitch, n.start, n.velocity) for n in tied.notes] == [
            (n.pitch, n.start, n.velocity) for n in plain.notes
        ]
        for before, after, next_start in zip(plain.notes, tied.notes, following, strict=True):
            if next_start is not None and before.end % length == 0:
                assert after.end == next_start
                held += after.end > before.end
            else:
                assert after == before
    assert held > len(SEEDS)  # most phrases hold a note over, many more than one


@pytest.mark.parametrize("chords", ["i VII", "i VI III VII", "iv V i VII"])
def test_over_chords_a_note_held_over_fits_every_chord_it_sounds_over(chords: str) -> None:
    settings = SETTINGS["legato"]
    held = 0
    for bars in (4, 8):
        progression = chords_by_bar(progression_in_key(chords, F_SHARP_MINOR), bars)
        by_bar = [chord_tones(chord, F_SHARP_MINOR) for chord in progression]
        length = F(bars)  # a section is a quarter of the phrase
        for seed in SEEDS:
            clip = generate_phrase(F_SHARP_MINOR, seed, bars=bars, settings=settings, chords=chords)
            for note in clip.notes:
                if note.end <= (note.start // length + 1) * length:
                    continue  # inside its section
                held += 1
                under = [by_bar[beat // 4] for beat in strong_beats(note)]
                assert note.pitch % 12 in frozenset.intersection(*under)
    assert held > len(SEEDS)


# Where notes may start

FIRST_HALF = tuple(F(k, 4) for k in range(8))
"""Every 16th of the first half of a bar."""

LIMITED = {
    "with the kicks": SETTINGS["with the kicks"],
    "with the kicks, legato": replace(SETTINGS["with the kicks"], staccato=0, legato=True),
    "a step in each half": MotifSettings(grid=Grid.EIGHTH, starts_on=(F(1, 2), F(5, 2))),
    "one step after the middle": MotifSettings(density=0.01, starts_on=(*FIRST_HALF, F(15, 4))),
}


@pytest.mark.parametrize("settings", LIMITED.values(), ids=LIMITED.keys())
@pytest.mark.parametrize("form", list(Form))
def test_every_note_of_a_phrase_starts_at_a_time_named(settings: MotifSettings, form: Form) -> None:
    for bars in (4, 8):
        for chords in (None, "i VI III VII"):
            for seed in range(40):
                clip = generate_phrase(
                    F_SHARP_MINOR, seed, bars=bars, form=form, settings=settings, chords=chords
                )

                assert all(note.start % 4 in settings.starts_on for note in clip.notes)
                assert all(a.end <= b.start for a, b in pairwise(clip.notes))
                assert clip.notes[-1].start >= clip.length - 4


def test_an_added_note_goes_only_at_a_time_named() -> None:
    ctx = context(settings=MotifSettings(starts_on=JERSEY_CLUB))
    single = (Note(60, F(1, 2), 1),)

    options = list(_candidates("A''", single, ctx, Random(1), 3))

    added = {note.start for option in options for note in option} - {F(1, 2)}
    assert added == {0, 1, F(3, 2), 2, F(11, 4)}  # the 5 others
    assert all(_add(single, ctx, Random(seed)) for seed in range(20))


def test_a_new_ending_with_no_note_after_the_middle_takes_the_first_time_named_there() -> None:
    starts_on = (*FIRST_HALF, F(13, 4), F(7, 2), F(15, 4))  # after the middle, from the e of 4
    settings = MotifSettings(density=0.01, starts_on=starts_on)
    forced = 0
    for seed in SEEDS:
        ended = _new_ending(SECTION, context(settings=settings), Random(seed), 3)
        second = [note.start for note in ended if note.start >= 2]
        # the new half's onsets are the first draws from the seed
        made = onsets(
            Random(seed), 1, Grid.SIXTEENTH, 0.01, settings.syncopation, starts_on=starts_on
        )

        assert second
        assert set(second) <= set(starts_on)
        if not any(start >= 2 for start in made):
            assert second == [F(13, 4)]
            forced += 1
    assert forced > 10


def test_resolving_a_silent_last_bar_adds_a_note_at_its_first_time_named() -> None:
    ctx = replace(context(settings=MotifSettings(starts_on=(F(1, 4), F(5, 2)))), length=F(8))
    held = (Note(64, F(1, 4), 1), Note(62, F(5, 2), 4))  # D3 held from the and of 3 into bar 2

    resolved = _resolve(held, ctx, Random(1))

    assert resolved[1] == Note(62, F(5, 2), F(3, 2), held[1].velocity)  # cut at the bar line
    assert resolved[2].start == F(17, 4)  # the e of 1, as no note may start on beat 1
    assert resolved[2].end == 8
    assert resolved[2].pitch == 60
