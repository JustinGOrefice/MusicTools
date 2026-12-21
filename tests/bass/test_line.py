from dataclasses import replace
from fractions import Fraction
from functools import cache
from itertools import pairwise
from random import Random

import pytest

from musictools.bass import (
    BASS_STYLES,
    SHORT,
    BassLine,
    BassSettings,
    bass_notes,
    generate_bass,
)
from musictools.drums import (
    PRESETS,
    DrumPattern,
    Hit,
    Instrument,
    Preset,
    Style,
    get_preset,
    play_preset,
)
from musictools.midi import Note
from musictools.theory import Chord, Key

F = Fraction
played = cache(play_preset)  # the same drums come up again and again
SEEDS = range(40)
F_SHARP_MINOR = Key.parse("F# minor")
KEYS = [Key.parse(key) for key in ("F# minor", "C harmonic minor", "B phrygian", "Eb major")]
PROGRESSIONS = [None, "i VI III VII", "i iv v", "I bVII"]


def lines(preset: Preset, key: Key, chords: str | None = None, bars: int = 4) -> list[BassLine]:
    """A bass line for each seed, over the preset played with that seed, in its style."""
    return [
        generate_bass(
            played(preset, seed, bars), key, seed, settings=BASS_STYLES[preset.style],
            chords=chords,
        )
        for seed in SEEDS
    ]  # fmt: skip


def kicks(preset: Preset, seed: int, bars: int = 4) -> set[Fraction]:
    return {hit.position for hit in played(preset, seed, bars).hits(Instrument.KICK)}


def bar_of(note: Note) -> int:
    return int(note.start // 4)


def bar_roots(line: BassLine) -> dict[int, int]:
    """The pitch each bar's first note plays, by bar, for the bars with a note."""
    firsts: dict[int, int] = {}
    for note in line.clip.notes:
        firsts.setdefault(bar_of(note), note.pitch)
    return firsts


# The issue's checks


@pytest.mark.parametrize("preset", PRESETS, ids=lambda preset: preset.name)
def test_every_note_is_in_the_key_and_register_and_none_overlap(preset: Preset) -> None:
    low, high = BASS_STYLES[preset.style].pitch_range()
    for key in KEYS:
        for chords in PROGRESSIONS:
            for line in lines(preset, key, chords):
                notes = line.clip.notes

                assert notes
                assert all(note.pitch in key for note in notes)
                assert all(low <= note.pitch <= high for note in notes)
                assert all(a.end <= b.start for a, b in pairwise(notes))
                assert notes[-1].end <= line.clip.length


@pytest.mark.parametrize("bars", [1, 4, 8])
@pytest.mark.parametrize("preset", PRESETS, ids=lambda preset: preset.name)
def test_every_note_starts_on_a_kick(preset: Preset, bars: int) -> None:
    for seed in SEEDS:
        drums = played(preset, seed, bars)
        line = generate_bass(drums, F_SHARP_MINOR, seed, settings=BASS_STYLES[preset.style])
        hits = {hit.position: hit for hit in drums.hits(Instrument.KICK)}

        assert {note.start for note in line.clip.notes} <= set(hits)
        assert all(note.velocity == hits[note.start].velocity for note in line.clip.notes)
        assert line.clip.length == drums.length


def test_the_same_seed_take_and_settings_give_the_same_line() -> None:
    preset = get_preset("drill-ghost-snare")
    for seed in range(20):
        drums = played(preset, seed, 8)
        first = generate_bass(drums, F_SHARP_MINOR, seed, take=2, chords="i VI III VII")

        assert first == generate_bass(drums, F_SHARP_MINOR, seed, take=2, chords="i VI III VII")


def test_a_known_line_comes_out_the_same_in_every_run() -> None:
    # pinned, so that seeding which changes from one run or machine to the next fails
    drums = played(get_preset("trap-sparse-kick"), 7, 4)
    plain = generate_bass(drums, F_SHARP_MINOR, 7, settings=BASS_STYLES[Style.TRAP])
    over = generate_bass(drums, F_SHARP_MINOR, 7, settings=BASS_STYLES[Style.TRAP],
                         chords="i VI III VII")  # fmt: skip

    assert [(n.pitch, n.start, n.duration, n.velocity) for n in plain.clip.notes] == [
        (30, 0, F(5, 2), 104), (30, F(5, 2), 2, 94), (30, F(9, 2), F(11, 4), 95),
        (30, F(29, 4), F(3, 4), 102), (30, 8, F(5, 2), 95), (42, F(21, 2), 2, 99),
        (30, F(25, 2), F(7, 2), 103),
    ]  # fmt: skip
    assert [(n.pitch, n.start, n.duration) for n in over.clip.notes] == [
        (30, 0, F(5, 2)), (30, F(5, 2), F(3, 2)), (26, F(9, 2), F(11, 4)),
        (26, F(29, 4), F(3, 4)), (33, 8, F(5, 2)), (45, F(21, 2), F(3, 2)),
        (28, F(25, 2), F(7, 2)),
    ]  # fmt: skip


def test_each_take_is_a_different_line_over_the_same_drums() -> None:
    drums = played(get_preset("drill-ghost-snare"), 5, 8)
    takes = {generate_bass(drums, F_SHARP_MINOR, 5, take=take).clip.notes for take in range(1, 11)}

    assert len(takes) == 10


# Rhythm


def test_the_first_kick_in_each_bar_always_starts_a_note() -> None:
    settings = BassSettings(density=1e-9)
    for preset in PRESETS:
        for seed in SEEDS:
            drums = played(preset, seed, 8)
            line = generate_bass(drums, F_SHARP_MINOR, seed, settings=settings)
            firsts: dict[int, Fraction] = {}
            for hit in drums.hits(Instrument.KICK):
                firsts.setdefault(int(hit.position // 4), hit.position)

            assert {note.start for note in line.clip.notes} == set(firsts.values())


def test_at_full_density_every_kick_starts_a_note() -> None:
    settings = BassSettings(density=1)
    for preset in PRESETS:
        line = generate_bass(played(preset, 3, 4), F_SHARP_MINOR, 3, settings=settings)

        assert {note.start for note in line.clip.notes} == kicks(preset, 3)


def test_more_density_gives_more_notes() -> None:
    preset = get_preset("drill-ghost-snare")

    def notes(density: float) -> int:
        settings = BassSettings(density=density)
        return sum(
            len(generate_bass(played(preset, s, 4), F_SHARP_MINOR, s, settings=settings)
                .clip.notes)
            for s in SEEDS
        )  # fmt: skip

    assert notes(0.3) < notes(0.6) < notes(0.9)


def gaps(line: BassLine) -> list[tuple[Note, Fraction]]:
    """Each note with the time until the next starts, or the loop ends."""
    notes = line.clip.notes
    starts = [note.start for note in notes[1:]] + [line.clip.length]
    return [(note, start - note.start) for note, start in zip(notes, starts, strict=True)]


def test_a_held_note_lasts_until_the_next_starts() -> None:
    settings = BassSettings(hold=1)
    for preset in PRESETS:
        for seed in range(10):
            line = generate_bass(played(preset, seed), F_SHARP_MINOR, seed, settings=settings)

            assert all(note.duration == gap for note, gap in gaps(line))


def test_a_note_cut_short_lasts_half_the_gap_and_at_most_an_8th() -> None:
    settings = BassSettings(hold=0)
    for preset in PRESETS:
        for seed in range(10):
            line = generate_bass(played(preset, seed), F_SHARP_MINOR, seed, settings=settings)

            assert all(note.duration == min(gap / 2, SHORT) for note, gap in gaps(line))


def held_share(style: Style) -> float:
    held = [
        note.duration == gap
        for preset in PRESETS
        if preset.style is style
        for line in lines(preset, F_SHARP_MINOR)
        for note, gap in gaps(line)
    ]
    return sum(held) / len(held)


def test_boom_bap_is_punchier_than_trap_and_drill_holds_longest() -> None:
    assert held_share(Style.BOOM_BAP) < held_share(Style.TRAP) < held_share(Style.DRILL)


# Pitch


def test_without_chords_each_bar_starts_on_the_tonic_in_the_roots_octave() -> None:
    for preset in PRESETS:
        for line in lines(preset, F_SHARP_MINOR, bars=8):
            assert set(bar_roots(line).values()) == {30}  # F#0, in Live's numbering


@pytest.mark.parametrize("style", list(Style))
def test_the_bass_is_mostly_the_root(style: Style) -> None:
    on_root = [
        note.pitch == 30
        for preset in PRESETS
        if preset.style is style
        for line in lines(preset, F_SHARP_MINOR)
        for note in line.clip.notes
    ]

    assert sum(on_root) / len(on_root) > 0.6  # 64% for West Coast to 90% for crunk


def test_moves_come_most_often_at_the_end_of_a_bar() -> None:
    last: list[bool] = []  # the last notes of bars that end no phrase
    middle: list[bool] = []
    for preset in PRESETS:
        for line in lines(preset, F_SHARP_MINOR, bars=8):
            notes = line.clip.notes
            for index, note in enumerate(notes[1:], 1):
                bar = bar_of(note)
                if bar_of(notes[index - 1]) != bar or bar in {3, 7}:
                    continue  # the first in its bar never moves; phrase ends have their own test
                ends_bar = index + 1 == len(notes) or bar_of(notes[index + 1]) != bar
                (last if ends_bar else middle).append(note.pitch != 30)

    assert sum(last) / len(last) > 1.5 * sum(middle) / len(middle)  # about 0.39 against 0.2


def second_notes(
    bars: int, settings: BassSettings, chords: str | None, seeds: range
) -> list[list[int]]:
    """The pitch of each bar's second note, for each seed, over kicks on beats 1 and 3."""
    drums = DrumPattern(bars, {Instrument.KICK: [Hit(4 * bar + beat) for bar in range(bars)
                                                 for beat in (0, 2)]})  # fmt: skip
    return [
        [note.pitch for note in generate_bass(drums, F_SHARP_MINOR, seed, settings=settings,
                                              chords=chords).clip.notes[1::2]]
        for seed in seeds
    ]  # fmt: skip


@pytest.mark.parametrize(("bars", "phrase_ends"), [(8, {3, 7}), (6, {3, 5})])
def test_moves_are_likelier_still_at_the_end_of_a_phrase_and_of_the_line(
    bars: int, phrase_ends: set[int]
) -> None:
    settings = BassSettings(density=1, moves=0.2)  # a last note moves 0.4, or 0.6 ending a phrase
    by_seed = second_notes(bars, settings, None, range(1000))
    shares = [sum(pitches[bar] != 30 for pitches in by_seed) / 1000 for bar in range(bars)]

    assert all(shares[bar] > 0.5 for bar in phrase_ends)
    assert all(shares[bar] < 0.5 for bar in set(range(bars)) - phrase_ends)


def moved(settings: BassSettings, chords: str | None = None, key: Key = F_SHARP_MINOR) -> set[int]:
    """Every pitch the bass leaves the root for, in many lines with moves on every note."""
    preset = get_preset("drill-ghost-snare")
    pitches = set()
    for seed in range(60):
        drums = played(preset, seed, 4)
        line = generate_bass(drums, key, seed, settings=replace(settings, moves=1), chords=chords)
        roots = bar_roots(line)
        pitches |= {note.pitch for note in line.clip.notes if note.pitch != roots[bar_of(note)]}
    return pitches


def test_an_octave_move_is_the_root_an_octave_up() -> None:
    assert moved(BassSettings(fifths=0, steps=0)) == {42}  # F#1


def test_a_fifth_move_is_the_fifth_above_the_root() -> None:
    assert moved(BassSettings(octaves=0, steps=0)) == {37}  # C#1


def test_a_step_leads_into_the_next_root() -> None:
    # on F#0 throughout, a step is to the scale note either side of it: E0 or G#0
    assert moved(BassSettings(octaves=0, fifths=0)) == {28, 32}
    # over F#0 D0 A0 E0, the last note of each bar steps to the next root from the side
    # it comes from: from F#0 down to D0 by E0, from D0 up to A0 by G#0, from A0 down to
    # E0 by F#0, and from E0 up round to F#0 by G#0, as E0 is where the bass already is
    settings = BassSettings(density=1, moves=1, octaves=0, fifths=0)
    for pitches in second_notes(4, settings, "i VI III VII", range(20)):
        assert pitches == [28, 32, 30, 32]


def moves_in(style: Style) -> list[str]:
    """The kind of each note off the root, over every preset of a style, in F# minor."""
    return [
        "octave" if note.pitch == 42 else "fifth" if note.pitch == 37 else "step"
        for preset in PRESETS
        if preset.style is style
        for line in lines(preset, F_SHARP_MINOR, bars=8)
        for note in line.clip.notes
        if note.pitch != 30
    ]


@pytest.mark.parametrize(("style", "favoured"), [
    (Style.TRAP, "octave"), (Style.DRILL, "step"), (Style.LOFI, "fifth"), (Style.CRUNK, "octave"),
    (Style.MEMPHIS, "octave"), (Style.ELECTRO, "octave"), (Style.JERSEY_CLUB, "fifth"),
])  # fmt: skip
def test_each_style_moves_most_the_way_it_favours(style: Style, favoured: str) -> None:
    kinds = moves_in(style)
    shares = {kind: kinds.count(kind) / len(kinds) for kind in ("octave", "fifth", "step")}

    assert max(shares, key=shares.__getitem__) == favoured
    assert shares[favoured] > 0.42  # 0.45 for Memphis to 0.71 for crunk; a third if even


@pytest.mark.parametrize(("style", "favoured", "rarest"), [
    (Style.BOOM_BAP, ("fifth", "step"), "octave"),
    (Style.WEST_COAST, ("octave", "step"), "fifth"),
    (Style.BOUNCE, ("octave", "fifth"), "step"),
])  # fmt: skip
def test_styles_that_favour_two_moves_make_both_and_rarely_the_third(
    style: Style, favoured: tuple[str, str], rarest: str
) -> None:
    kinds = moves_in(style)

    assert min(kinds.count(kind) for kind in favoured) / len(kinds) > 0.3  # 0.33 to 0.44
    assert kinds.count(rarest) / len(kinds) < 0.27  # 0.17 to 0.20; a third if all were even


def test_a_fifth_the_key_lacks_is_not_played() -> None:
    # under G#dim in F# minor, the fifth above G# is D#, which the key does not have
    assert moved(BassSettings(octaves=0, steps=0), chords="ii°") == set()


# Chords


@pytest.mark.parametrize(
    ("key", "chords", "roots"),
    [
        ("F# minor", "i VI III VII", [30, 26, 33, 28]),  # F#0 D0 A0 E0
        ("F# minor", "i iv", [30, 35, 30, 35]),  # F#0 B0, round again
        ("F# harmonic minor", "i VI III VII", [30, 26, 33, 35]),  # E is not in the key: B
        ("C minor", "Cm Fm Ab G", [24, 29, 32, 31]),
    ],
)
def test_with_chords_each_bar_starts_on_its_chords_root(
    key: str, chords: str, roots: list[int]
) -> None:
    for preset in PRESETS:
        line = generate_bass(played(preset, 2, 4), Key.parse(key), 2, chords=chords)

        assert bar_roots(line) == {bar: roots[bar] for bar in bar_roots(line)}


def test_with_chords_no_note_rings_into_a_bar_with_another_root() -> None:
    roots = [30, 26, 33, 28]  # i VI III VII in F# minor
    for preset in PRESETS:  # trap-sparse-kick and lofi-sleepy start some bars late
        for line in lines(preset, F_SHARP_MINOR, "i VI III VII"):
            for note in line.clip.notes:
                bar = bar_of(note)
                rung_into = [later for later in range(bar + 1, 4) if 4 * later < note.end]

                assert all(roots[later] == roots[bar] for later in rung_into)


def test_with_chords_a_note_still_holds_into_a_bar_with_the_same_root() -> None:
    settings = BassSettings(density=1, hold=1)
    drums = DrumPattern(4, {Instrument.KICK: [Hit(0), Hit(6), Hit(9), Hit(14)]})
    line = generate_bass(drums, F_SHARP_MINOR, 1, settings=settings, chords="i i iv iv")

    # the note on beat 3 of bar 2 stops at bar 3, where iv takes over from i
    spans = [(int(note.start), int(note.end)) for note in line.clip.notes]
    assert spans == [(0, 6), (6, 8), (9, 14), (14, 16)]


def test_a_line_names_the_chords_it_follows() -> None:
    drums = played(get_preset("trap-open-hat"), 1, 4)
    line = generate_bass(drums, F_SHARP_MINOR, 1, chords="i VI III VII")

    assert " ".join(map(str, line.chords)) == "F#m D A E"
    assert generate_bass(drums, F_SHARP_MINOR, 1).chords == ()


@pytest.mark.parametrize("octave", [-1, 0, 3, 6])
def test_the_roots_sit_in_the_octave_asked_for(octave: int) -> None:
    settings = BassSettings(octave=octave)
    bottom = (octave + 2) * 12
    for seed in range(10):
        drums = played(get_preset("trap-sparse-kick"), seed, 4)
        line = generate_bass(drums, Key.parse("B minor"), seed, settings=settings, chords="i iv")

        assert {note.pitch for note in line.clip.notes} >= {bottom + 11, bottom + 4}  # B and E
        low, high = settings.pitch_range()
        assert all(low <= note.pitch <= high for note in line.clip.notes)


def test_the_register_runs_a_step_below_the_roots_octave_to_an_octave_above() -> None:
    assert BassSettings().pitch_range() == (21, 47)  # A-1 to B1
    assert BassSettings(octave=6).pitch_range() == (93, 119)


# Styles and settings


def test_every_style_has_bass_settings() -> None:
    assert set(BASS_STYLES) == set(Style)


def test_trap_jumps_octaves_drill_steps_and_lofi_falls_to_the_fifth() -> None:
    trap, drill, lofi = BASS_STYLES[Style.TRAP], BASS_STYLES[Style.DRILL], BASS_STYLES[Style.LOFI]

    assert trap.octaves > max(trap.fifths, trap.steps)
    assert drill.steps > max(drill.octaves, drill.fifths)
    assert lofi.fifths > max(lofi.octaves, lofi.steps)
    assert drill.moves > trap.moves


def test_the_styles_from_15_play_their_bass_their_own_way() -> None:
    west_coast, crunk, memphis, bounce, electro, jersey_club = (
        BASS_STYLES[style]
        for style in (Style.WEST_COAST, Style.CRUNK, Style.MEMPHIS, Style.BOUNCE,
                      Style.ELECTRO, Style.JERSEY_CLUB)
    )  # fmt: skip

    assert west_coast.moves == max(settings.moves for settings in BASS_STYLES.values())
    assert crunk.steps == 0  # an 808 that jumps, never walks
    assert crunk.density == max(settings.density for settings in BASS_STYLES.values())
    assert memphis.hold > 0.8  # few, long notes
    assert max(bounce.hold, electro.hold, jersey_club.hold) < 0.5  # short and punchy


@pytest.mark.parametrize(
    ("changes", "error", "message"),
    [
        ({"octave": -2}, ValueError, "octave must be from -1 to 6, not -2"),
        ({"octave": 7}, ValueError, "octave must be from -1 to 6, not 7"),
        ({"octave": 0.0}, TypeError, "octave must be an int"),
        ({"density": 0}, ValueError, "density must be more than 0 and at most 1"),
        ({"hold": 1.5}, ValueError, "hold must be from 0 to 1"),
        ({"moves": -0.1}, ValueError, "moves must be from 0 to 1"),
        ({"octaves": -1}, ValueError, "octaves must be 0 or more, not -1"),
        ({"fifths": float("nan")}, ValueError, "fifths must be 0 or more"),
        ({"steps": "1"}, TypeError, "steps must be a number"),
        ({"steps": True}, TypeError, "steps must be a number"),
        ({"octaves": 0, "fifths": 0, "steps": 0}, ValueError, "cannot all be 0"),
    ],
)
def test_bad_settings_are_refused(
    changes: dict[str, object], error: type[Exception], message: str
) -> None:
    with pytest.raises(error, match=message):
        BassSettings(**changes)  # type: ignore[arg-type]  # deliberately wrong types


DRUMS = played(get_preset("trap-sparse-kick"), 1, 4)


@pytest.mark.parametrize(
    ("arguments", "error", "message"),
    [
        ({"drums": "trap-sparse-kick"}, TypeError, "drums must be a DrumPattern"),
        ({"key": "F# minor"}, TypeError, "key must be a Key"),
        ({"seed": "1"}, TypeError, "seed must be an int"),
        ({"take": 0}, ValueError, "take must be 1 or more, not 0"),
        ({"take": 1.0}, TypeError, "take must be an int"),
        ({"settings": {"octave": 1}}, TypeError, "settings must be BassSettings or None"),
        ({"chords": "i VI III VII iv"}, ValueError, "5 chords do not fit in 4 bars"),
        ({"chords": "Bb", "key": Key.parse("F# minor pentatonic")}, ValueError,
         "Bb has none of the notes of F# minor pentatonic"),
        ({"drums": DrumPattern(1, {Instrument.SNARE: [Hit(1)]})}, ValueError,
         "the drums have no kick for the bass to follow"),
    ],
)  # fmt: skip
def test_bad_arguments_are_refused(
    arguments: dict[str, object], error: type[Exception], message: str
) -> None:
    given: dict[str, object] = {"drums": DRUMS, "key": F_SHARP_MINOR, "seed": 1} | arguments
    with pytest.raises(error, match=message):
        generate_bass(**given)  # type: ignore[arg-type]  # deliberately wrong types


def test_bass_notes_needs_a_chord_for_each_bar() -> None:
    with pytest.raises(ValueError, match="a bass line of 4 bars needs a chord for each, not 2"):
        bass_notes(Random(1), F_SHARP_MINOR, DRUMS, BassSettings(), [Chord.parse("F#m")] * 2)


def test_bass_notes_refuses_a_chord_with_no_note_in_the_key() -> None:
    chords = [Chord.parse("Bb")] * 4
    with pytest.raises(ValueError, match="Bb has none of the notes of F# minor pentatonic"):
        bass_notes(Random(1), Key.parse("F# minor pentatonic"), DRUMS, BassSettings(), chords)
