from dataclasses import replace
from fractions import Fraction
from functools import cache
from itertools import pairwise
from random import Random

import pytest

from musictools.bass import (
    BASS_STYLES,
    END_OF_BAR,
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

    assert sum(on_root) / len(on_root) > 0.65  # 72% for drill to 83% for trap


def moves_by_place() -> tuple[float, float]:
    """How often a note leaves the root on the last note of a bar, and elsewhere after
    the first."""
    last: list[bool] = []
    middle: list[bool] = []
    for preset in PRESETS:
        for line in lines(preset, F_SHARP_MINOR, bars=8):
            notes = line.clip.notes
            for index, note in enumerate(notes[1:], 1):
                if bar_of(notes[index - 1]) != bar_of(note):
                    continue  # the first in its bar never moves
                ends_bar = index + 1 == len(notes) or bar_of(notes[index + 1]) != bar_of(note)
                (last if ends_bar else middle).append(note.pitch != 30)
    return sum(last) / len(last), sum(middle) / len(middle)


def test_moves_come_most_often_at_the_end_of_a_bar() -> None:
    last, middle = moves_by_place()

    assert last > middle * (END_OF_BAR - 0.5)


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
    # over F#0 D0 A0 E0, a step goes either side of the bar's own root, or at the end of
    # the bar, to the side of the next root the bass comes from: from D0 below A0, G#0
    steps = moved(BassSettings(octaves=0, fifths=0), chords="i VI III VII")
    assert steps <= {25, 26, 28, 30, 32, 35}  # C#0 D0 E0 F#0 G#0 B0
    assert {25, 35} <= steps  # below D0, and above A0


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
