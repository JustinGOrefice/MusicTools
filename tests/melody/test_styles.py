import hashlib
from collections.abc import Sequence
from dataclasses import replace
from fractions import Fraction
from functools import cache
from itertools import pairwise, product
from statistics import mean

import pytest

from musictools.drums import GHOST, STYLE_FEELS, Instrument, Preset, Style, presets_for
from musictools.feel import swing_time
from musictools.melody import (
    MELODY_STYLE_NAMES,
    MELODY_STYLES,
    Form,
    Grid,
    Melody,
    MotifSettings,
    chord_pitch_classes,
    generate_melody,
    home_pitch_classes,
)
from musictools.melody.phrase import VARIATION_ROOM
from musictools.melody.rhythm import open_steps
from musictools.melody.styles import _rejoined
from musictools.midi import TICKS_PER_BEAT, Clip, Note, midi_bytes
from musictools.theory import (
    DORIAN,
    HARMONIC_MINOR,
    MAJOR,
    MINOR_PENTATONIC,
    NATURAL_MINOR,
    PHRYGIAN,
    Key,
    parse_progression,
)

F = Fraction
SEEDS = range(60)
DEFAULT = MotifSettings()


def test_melodies_come_in_every_drum_style() -> None:
    # a new drum style needs a melody style too, or `melody generate --style` would take
    # it and fail with a KeyError
    assert set(MELODY_STYLES) == set(Style)
    assert list(MELODY_STYLES) == [
        Style.TRAP, Style.BOOM_BAP, Style.DRILL, Style.LOFI, Style.WEST_COAST, Style.CRUNK,
        Style.MEMPHIS, Style.BOUNCE, Style.ELECTRO, Style.JERSEY_CLUB,
    ]  # fmt: skip
    assert MELODY_STYLE_NAMES == (
        "boom-bap, trap, drill, lofi, west-coast, crunk, memphis, bounce, electro, jersey-club"
    )


@pytest.mark.parametrize(
    ("style", "scales"),
    [
        (Style.TRAP, {HARMONIC_MINOR, PHRYGIAN}),
        (Style.BOOM_BAP, {DORIAN, MINOR_PENTATONIC}),
        (Style.DRILL, {NATURAL_MINOR, HARMONIC_MINOR}),
        (Style.LOFI, {DORIAN, MAJOR}),
        (Style.WEST_COAST, {MINOR_PENTATONIC, DORIAN}),
        (Style.CRUNK, {NATURAL_MINOR, HARMONIC_MINOR}),
        (Style.MEMPHIS, {PHRYGIAN, NATURAL_MINOR}),
        (Style.BOUNCE, {MINOR_PENTATONIC, NATURAL_MINOR}),
        (Style.ELECTRO, {NATURAL_MINOR, PHRYGIAN}),
        (Style.JERSEY_CLUB, {NATURAL_MINOR, MINOR_PENTATONIC}),
    ],
)
def test_each_style_has_its_scales(style: Style, scales: set[object]) -> None:
    assert set(MELODY_STYLES[style].scales) == scales


def notes_a_bar(settings: MotifSettings) -> float:
    """About how many notes start in a bar: a share of the grid's steps there where the
    settings let a note start."""
    return settings.density * len(open_steps(F(4), settings.grid, settings.starts_on))


def test_trap_is_sparse_high_and_repeats_notes() -> None:
    trap, boom_bap = MELODY_STYLES[Style.TRAP].motif, MELODY_STYLES[Style.BOOM_BAP].motif

    assert trap.octave > boom_bap.octave
    assert notes_a_bar(trap) < notes_a_bar(boom_bap)
    assert trap.repeats > DEFAULT.repeats


# Bounce starts as many notes a bar as boom bap, on twice the share of half the steps, and
# electro more, on 16ths. Jersey club starts fewer, on 16ths too, but at 140 BPM against
# 90, more a second.
@pytest.mark.parametrize(
    ("style", "grid"),
    [
        (Style.TRAP, Grid.EIGHTH),
        (Style.DRILL, Grid.QUARTER_TRIPLET),
        (Style.LOFI, Grid.EIGHTH),
        (Style.WEST_COAST, Grid.EIGHTH),
        (Style.CRUNK, Grid.SIXTEENTH),
        (Style.MEMPHIS, Grid.EIGHTH),
    ],
)
def test_the_other_styles_move_slower_than_boom_bap(style: Style, grid: Grid) -> None:
    settings = MELODY_STYLES[style].motif

    assert settings.grid is grid
    assert notes_a_bar(settings) < notes_a_bar(MELODY_STYLES[Style.BOOM_BAP].motif)


def test_drill_leaps_wider_on_triplets() -> None:
    drill = MELODY_STYLES[Style.DRILL].motif

    assert drill.grid is Grid.QUARTER_TRIPLET
    assert drill.largest_leap > DEFAULT.largest_leap
    assert drill.leaps > DEFAULT.leaps


def test_lofi_moves_like_an_arpeggio() -> None:
    assert MELODY_STYLES[Style.LOFI].motif.arpeggio >= 0.5


def test_west_coast_is_high_sparse_and_held_like_a_lead() -> None:
    west_coast = MELODY_STYLES[Style.WEST_COAST].motif
    others = [style.motif for name, style in MELODY_STYLES.items() if name is not Style.WEST_COAST]

    assert west_coast.octave == MELODY_STYLES[Style.TRAP].motif.octave
    assert west_coast.octave > MELODY_STYLES[Style.BOOM_BAP].motif.octave
    assert all(notes_a_bar(west_coast) < notes_a_bar(other) for other in others)
    assert west_coast.repeats < DEFAULT.repeats
    assert west_coast.staccato == 0
    assert west_coast.legato
    assert not any(other.legato for other in others)


def mean_length(style: Style, bars: int) -> Fraction:
    """How long the notes of the style's melodies last on average, in beats."""
    melodies = [generate_melody(style, "F#", seed, bars=bars) for seed in SEEDS]
    notes = [note for melody in melodies for note in melody.clip.notes]
    return sum((note.duration for note in notes), F(0)) / len(notes)


@pytest.mark.parametrize("bars", [4, 8])
def test_west_coast_holds_its_notes_longer_than_the_first_four_styles(bars: int) -> None:
    west_coast = mean_length(Style.WEST_COAST, bars)
    for style in (Style.BOOM_BAP, Style.TRAP, Style.DRILL, Style.LOFI):
        assert west_coast > mean_length(style, bars)


def notes_over_the_bar_line(style: Style, settings: MotifSettings | None = None) -> int:
    """How many notes of the style's 4-bar melodies are held over a bar line, give or take
    the drums' loose timing, which moves a note's start and end together."""
    loose = STYLE_FEELS[style].timing_spread
    held = 0
    for seed in SEEDS:
        for note in generate_melody(style, "F#", seed, settings=settings).clip.notes:
            bar_line = ((note.start + loose) // 4 + 1) * 4
            held += note.end > bar_line + loose
    return held


@pytest.mark.parametrize("bars", [4, 8])
@pytest.mark.parametrize("chords", [None, "i VI III VII", "i VII"])
def test_west_coast_notes_run_into_each_other_but_for_its_rests(
    bars: int, chords: str | None
) -> None:
    step = MELODY_STYLES[Style.WEST_COAST].motif.grid.step
    loose = 2 * STYLE_FEELS[Style.WEST_COAST].timing_spread
    touching = rests = 0
    for seed in range(100):
        melody = generate_melody(Style.WEST_COAST, "F#", seed, bars=bars, chords=chords)
        for note, following in pairwise(melody.clip.notes):
            gap = following.start - note.end
            # a rest is where a variation drops a note, a new ending starts late or the
            # chords block a hold: a step or more on the grid
            assert gap == 0 or gap >= step - loose
            touching += gap == 0
            rests += gap > 0
    assert touching > 5 * rests


def test_rejoining_closes_only_the_gaps_the_feel_opened() -> None:
    before = [Note(60, 1, 1), Note(62, 2, 1), Note(64, 4, 1)]  # a rest before E3
    loosened = [Note(60, 1 - F(1, 96), 1), Note(62, 2 + F(1, 96), 1), Note(64, 4 - F(1, 96), 1)]

    assert _rejoined(before, loosened) == [
        Note(60, 1 - F(1, 96), 1 + F(2, 96)),  # runs into D3 again
        loosened[1],  # still rests before E3
        loosened[2],
    ]


def test_west_coast_holds_notes_over_the_bar_line_as_a_legato_lead_does() -> None:
    settings = MELODY_STYLES[Style.WEST_COAST].motif

    assert notes_over_the_bar_line(Style.WEST_COAST) > len(SEEDS)  # about 2 a melody
    # a 4-bar melody's sections are a bar each, and without legato a note stops at the end
    assert notes_over_the_bar_line(Style.WEST_COAST, replace(settings, legato=False)) == 0


def test_crunk_is_a_mid_riff_of_short_repeated_notes_in_one_rhythm() -> None:
    crunk = MELODY_STYLES[Style.CRUNK]
    others = [style.motif for name, style in MELODY_STYLES.items() if name is not Style.CRUNK]

    assert crunk.motif.octave == MELODY_STYLES[Style.BOOM_BAP].motif.octave == 3
    assert crunk.motif.repeats > DEFAULT.repeats
    assert crunk.motif.staccato > DEFAULT.staccato
    assert not crunk.motif.legato
    assert crunk.motif.ostinato
    assert not any(other.ostinato for other in others)
    assert crunk.forms == (Form.AAAB, Form.AA1AA2)  # no ABAB, which changes half the loop


def by_bar(clip: Clip) -> list[list[Note]]:
    """The notes that start in each bar of the clip, timed from the start of their bar."""
    bars: list[list[Note]] = [[] for _ in range(clip.length // 4)]
    for note in clip.notes:
        bar = note.start // 4
        bars[bar].append(Note(note.pitch, note.start - 4 * bar, note.duration, note.velocity))
    return bars


def rhythm(notes: Sequence[Note]) -> list[tuple[Fraction, Fraction]]:
    """The notes' starts and lengths."""
    return [(note.start, note.duration) for note in notes]


@pytest.mark.parametrize("chords", [None, "i VI III VII"])
def test_crunks_second_bar_answers_its_first_in_the_same_rhythm(chords: str | None) -> None:
    answered = 0
    for seed in SEEDS:
        call, answer, *_ = by_bar(
            generate_melody(Style.CRUNK, "G", seed, bars=8, chords=chords).clip
        )

        assert rhythm(answer) == rhythm(call)
        answered += [note.pitch for note in answer] != [note.pitch for note in call]
    assert answered > len(SEEDS) / 2  # on other notes, in almost every melody


@pytest.mark.parametrize("chords", [None, "i VI III VII"])
def test_a_crunk_riff_comes_round_almost_unchanged(chords: str | None) -> None:
    def bars_like_the_first(settings: MotifSettings) -> list[int]:
        counts = []
        for seed in SEEDS:
            melody = generate_melody(Style.CRUNK, "G", seed, bars=8, settings=settings,
                                     chords=chords)  # fmt: skip
            rhythms = [rhythm(bar) for bar in by_bar(melody.clip)]
            counts.append(rhythms.count(rhythms[0]))
        return counts

    crunk = MELODY_STYLES[Style.CRUNK].motif
    # B's turnaround changes one bar, and each variation in AA'AA'' one at most
    assert min(bars_like_the_first(crunk)) >= 6
    # without ostinato, the motif's two bars differ, so at most half the bars are like bar 1
    assert mean(bars_like_the_first(replace(crunk, ostinato=False))) < 5


def test_ostinato_changes_nothing_in_a_4_bar_crunk_melody() -> None:
    # its sections are a bar long, so the motif is a one-bar riff either way
    off = replace(MELODY_STYLES[Style.CRUNK].motif, ostinato=False)
    for seed in SEEDS:
        melody = generate_melody(Style.CRUNK, "G", seed)

        assert melody == generate_melody(Style.CRUNK, "G", seed, settings=off)


def test_memphis_is_a_narrow_low_riff_of_short_repeated_notes() -> None:
    memphis = MELODY_STYLES[Style.MEMPHIS].motif
    others = [style.motif for name, style in MELODY_STYLES.items() if name is not Style.MEMPHIS]

    assert memphis.octave < MELODY_STYLES[Style.TRAP].motif.octave
    assert memphis.octave < MELODY_STYLES[Style.WEST_COAST].motif.octave
    assert all(memphis.span < other.span for other in others)
    assert memphis.staccato > MELODY_STYLES[Style.TRAP].motif.staccato
    assert memphis.repeats > DEFAULT.repeats
    assert memphis.leaps <= DEFAULT.leaps


def sections(notes: Sequence[Note], length: Fraction) -> list[list[tuple[object, ...]]]:
    """The notes of each of a phrase's four sections, `length` beats each, timed from the
    section's start."""
    return [
        [
            (note.pitch, note.start - index * length, note.duration, note.velocity)
            for note in notes
            if index * length <= note.start < (index + 1) * length
        ]
        for index in range(4)
    ]


@pytest.mark.parametrize("bars", [4, 8])
def test_memphis_plays_its_riff_three_times_then_with_a_new_ending(bars: int) -> None:
    assert MELODY_STYLES[Style.MEMPHIS].forms == (Form.AAAB,)
    for seed in SEEDS:
        melody = generate_melody(Style.MEMPHIS, "F#", seed, bars=bars)
        first, second, third, last = sections(melody.clip.notes, F(bars))  # a quarter each

        assert first == second == third  # note for note: the feel never loosens it
        assert last != first


@pytest.mark.parametrize("bars", [4, 8])
def test_memphis_keeps_to_a_few_notes_from_the_tonic_to_the_minor_sixth(bars: int) -> None:
    def pitches(melody: Melody) -> set[int]:
        return {note.pitch for note in melody.clip.notes}

    memphis = [generate_melody(Style.MEMPHIS, "F#", seed, bars=bars) for seed in SEEDS]
    trap = [generate_melody(Style.TRAP, "F#", seed, bars=bars) for seed in SEEDS]
    for melody in memphis:
        tonic = melody.key.pitch(0, 3)
        assert all(tonic <= pitch <= tonic + 8 for pitch in pitches(melody))  # a minor sixth
    # about 3 a melody in 4 bars and 4 in 8, against trap's 4 and 5 or 6
    assert sum(len(pitches(m)) for m in memphis) < sum(len(pitches(m)) for m in trap)


@pytest.mark.parametrize("bars", [4, 8])
def test_memphis_notes_are_more_detached_than_traps(bars: int) -> None:
    def sounding_and_rests(style: Style) -> tuple[Fraction, Fraction]:
        """The share of the time a note sounds, and of notes a rest follows."""
        melodies = [generate_melody(style, "F#", seed, bars=bars) for seed in SEEDS]
        held = sum((note.duration for m in melodies for note in m.clip.notes), F(0))
        changes = [b.start > a.end for m in melodies for a, b in pairwise(m.clip.notes)]
        return held / sum(m.clip.length for m in melodies), F(sum(changes), len(changes))

    memphis_sounding, memphis_rests = sounding_and_rests(Style.MEMPHIS)
    trap_sounding, trap_rests = sounding_and_rests(Style.TRAP)

    assert memphis_sounding < trap_sounding  # about two thirds of the time, against 3 quarters
    assert memphis_rests > trap_rests  # after over half its notes, against trap's 43%


def test_bounce_is_a_high_busy_arpeggio_of_short_notes_on_8ths() -> None:
    bounce = MELODY_STYLES[Style.BOUNCE]
    settings = bounce.motif
    others = [style.motif for name, style in MELODY_STYLES.items() if name is not Style.BOUNCE]
    on_8ths = [other for other in others if other.grid is Grid.EIGHTH]

    assert settings.grid is Grid.EIGHTH
    assert settings.octave == MELODY_STYLES[Style.TRAP].motif.octave
    assert settings.octave > MELODY_STYLES[Style.BOOM_BAP].motif.octave
    assert on_8ths
    assert all(notes_a_bar(settings) > notes_a_bar(other) for other in on_8ths)
    assert all(settings.arpeggio > other.arpeggio for other in others)
    assert settings.leaps == 0
    assert settings.repeats < DEFAULT.repeats
    assert settings.staccato > DEFAULT.staccato
    assert not settings.legato
    assert set(bounce.forms) == {Form.AAAB, Form.ABAB}  # both keep the motif's first half


@pytest.mark.parametrize("bars", [4, 8])
def test_every_bounce_section_starts_the_same_way_so_the_figure_loops(bars: int) -> None:
    for seed in SEEDS:
        melody = generate_melody(Style.BOUNCE, "F#", seed, bars=bars)
        section = melody.clip.length / 4
        halves = {
            tuple(
                (note.pitch, note.start - first)
                for note in melody.clip.notes
                if first <= note.start < first + section / 2
            )
            for first in (number * section for number in range(4))
        }

        (half,) = halves
        assert half


@pytest.mark.parametrize("bars", [4, 8])
def test_bounce_runs_up_and_down_through_the_chord(bars: int) -> None:
    melodies = [generate_melody(Style.BOUNCE, "F#", seed, bars=bars) for seed in SEEDS]
    notes = [(note.pitch, melody.key) for melody in melodies for note in melody.clip.notes]
    moves = [abs(b.pitch - a.pitch) for melody in melodies for a, b in pairwise(melody.clip.notes)]

    # about 94% and 82-85%, against 64-81% and 18-58% in the other styles
    assert sum(pitch % 12 in chord_pitch_classes(key) for pitch, key in notes) >= 0.9 * len(notes)
    assert sum(3 <= move <= 7 for move in moves) >= 0.75 * len(moves)  # a third to a fifth


@pytest.mark.parametrize("bars", [4, 8])
def test_bounce_strikes_shorter_notes_than_trap_lofi_and_west_coast(bars: int) -> None:
    bounce = mean_length(Style.BOUNCE, bars)
    for style in (Style.TRAP, Style.LOFI, Style.WEST_COAST):
        assert bounce < mean_length(style, bars)


def test_electro_is_a_busy_riff_cut_short_in_full_time() -> None:
    electro = MELODY_STYLES[Style.ELECTRO]
    riff, boom_bap = electro.motif, MELODY_STYLES[Style.BOOM_BAP].motif

    assert riff.grid is Grid.SIXTEENTH
    assert notes_a_bar(riff) > notes_a_bar(boom_bap)
    assert riff.syncopation == 0.5  # every step as likely as the next, as on a step sequencer
    assert riff.staccato == 1  # every note cut short, as a sequencer's gate cuts it
    assert riff.arpeggio > 0  # moves through the chord, as an arpeggiated riff does
    assert riff.octave == boom_bap.octave < MELODY_STYLES[Style.TRAP].motif.octave  # mid
    assert set(electro.forms) == {Form.AAAB, Form.AA1AA2}
    assert not any(preset.half_time for preset in presets_for(Style.ELECTRO))  # full time


@cache
def electro_melodies(bars: int, chords: str | None = None) -> tuple[Melody, ...]:
    return tuple(
        generate_melody(Style.ELECTRO, "F#", seed, bars=bars, chords=chords) for seed in range(100)
    )


@pytest.mark.parametrize("bars", [4, 8])
def test_electro_plays_busy_16ths_with_every_step_alike(bars: int) -> None:
    notes = [note for melody in electro_melodies(bars) for note in melody.clip.notes]
    off_the_8ths = [note for note in notes if note.start % F(1, 2) == F(1, 4)]

    assert 7 < len(notes) / (100 * bars) < 9  # about 8 a bar
    # the e and a of each beat, half the steps, which 8ths and triplets have no step on
    assert len(off_the_8ths) > 0.4 * len(notes)


@pytest.mark.parametrize("bars", [4, 8])
@pytest.mark.parametrize("chords", [None, "i VI III VII"])
def test_electro_cuts_its_notes_short_as_a_sequencers_gate_does(
    bars: int, chords: str | None
) -> None:
    pairs = rests = notes = short = 0
    for melody in electro_melodies(bars, chords):
        section = melody.clip.length / 4
        for note, following in pairwise(melody.clip.notes):
            rest = following.start > note.end
            # every note of the motif, the first section, stops before the next starts
            assert rest or note.start >= section
            pairs += 1
            rests += rest
        notes += len(melody.clip.notes)
        short += sum(note.duration <= F(1, 4) for note in melody.clip.notes)
    # a note a variation adds, or one cut off where a new ending starts, can run into the next
    assert rests > 0.95 * pairs  # measured 98-99%
    assert short > 0.8 * notes  # at most a 16th long; measured 86%


@pytest.mark.parametrize("bars", [4, 8])
def test_an_electro_riff_loops_exactly_without_chords(bars: int) -> None:
    looped = 0
    for melody in electro_melodies(bars):
        if melody.form is not Form.AAAB:
            continue
        length = melody.clip.length / 4
        first, second, third = (
            [
                (note.pitch, note.start - index * length, note.duration, note.velocity)
                for note in melody.clip.notes
                if index * length <= note.start < (index + 1) * length
            ]
            for index in range(3)
        )
        assert first == second == third
        looped += 1
    assert looped > 30  # about half the seeds choose AAAB


def test_electro_sits_mid_between_the_tonic_in_octave_3_and_an_octave_up() -> None:
    above = [
        mean(note.pitch for note in melody.clip.notes) - melody.key.pitch(0, 3)
        for bars in (4, 8)
        for melody in electro_melodies(bars)
    ]

    assert 0 < mean(above) < 12  # measured 5.4 to 5.6 semitones above the tonic


JERSEY_KICKS = (F(0), F(1), F(2), F(11, 4), F(7, 2))
"""Where Jersey club's five kicks fall in every bar: 1, 2, 3, the a of 3 and the and of 4."""


def test_jersey_club_plays_short_repeated_notes_on_16ths_in_the_mid_register() -> None:
    jersey_club = MELODY_STYLES[Style.JERSEY_CLUB]
    settings = jersey_club.motif
    # electro's riff is cut shorter still, as a step sequencer's gate cuts every note
    others = [
        style.motif
        for name, style in MELODY_STYLES.items()
        if name not in {Style.JERSEY_CLUB, Style.ELECTRO}
    ]

    assert settings.grid is Grid.SIXTEENTH
    assert settings.octave == MELODY_STYLES[Style.BOOM_BAP].motif.octave
    assert settings.octave < MELODY_STYLES[Style.TRAP].motif.octave
    assert settings.octave < MELODY_STYLES[Style.WEST_COAST].motif.octave
    assert settings.repeats > DEFAULT.repeats
    assert settings.largest_leap == 12
    assert all(settings.staccato > other.staccato for other in others)
    assert 4 <= notes_a_bar(settings) <= 5  # 0.7 of the 6 places a stab can start
    assert set(jersey_club.forms) == {Form.AAAB, Form.ABAB}


def test_only_jersey_club_limits_where_its_notes_start() -> None:
    assert DEFAULT.starts_on == ()
    assert MELODY_STYLES[Style.JERSEY_CLUB].motif.starts_on
    assert not any(
        style.motif.starts_on
        for name, style in MELODY_STYLES.items()
        if name is not Style.JERSEY_CLUB
    )


def from_the_nearest_kick(time: Fraction) -> Fraction:
    """How far a time in a bar is from the nearest Jersey club kick, the next bar's first
    included."""
    return min(abs(time - kick) for kick in (*JERSEY_KICKS, F(4)))


@pytest.mark.parametrize("preset", presets_for(Style.JERSEY_CLUB), ids=lambda preset: preset.name)
def test_jersey_club_starts_its_stabs_with_the_first_four_kicks_of_its_drums(
    preset: Preset,
) -> None:
    starts_on = set(MELODY_STYLES[Style.JERSEY_CLUB].motif.starts_on)
    kicks = [hit.position for hit in preset.pattern.hits(Instrument.KICK) if hit.velocity != GHOST]
    for bar in range(preset.pattern.bars):
        in_bar = sorted(kick - 4 * bar for kick in kicks if 4 * bar <= kick < 4 * (bar + 1))

        assert in_bar == list(JERSEY_KICKS)
        assert starts_on & set(in_bar) == set(in_bar[:4])  # the and of 4 is the kick's and 808's
    # the others are the only places between the kicks an 8th clear of them
    assert {time for time in starts_on - set(JERSEY_KICKS)} == {
        F(k, 4) for k in range(16) if from_the_nearest_kick(F(k, 4)) == F(1, 2)
    }


@pytest.mark.parametrize("bars", [4, 8])
@pytest.mark.parametrize("chords", [None, "i VI III VII", "i iv"])
def test_no_jersey_club_stab_starts_a_16th_from_a_kick(bars: int, chords: str | None) -> None:
    starts_on = MELODY_STYLES[Style.JERSEY_CLUB].motif.starts_on
    for seed in SEEDS:
        melody = generate_melody(Style.JERSEY_CLUB, "F#", seed, bars=bars, chords=chords)

        # the feel is straight and tight, so a note starts exactly where it was placed
        assert all(note.start % 4 in starts_on for note in melody.clip.notes)
        assert all(from_the_nearest_kick(note.start % 4) != F(1, 4) for note in melody.clip.notes)


@pytest.mark.parametrize("bars", [4, 8])
def test_most_jersey_club_stabs_start_with_a_kick(bars: int) -> None:
    melodies = [generate_melody(Style.JERSEY_CLUB, "F#", seed, bars=bars) for seed in SEEDS]
    starts = [note.start for melody in melodies for note in melody.clip.notes]
    kicks_a_bar = [
        sum(4 * bar + kick in melody_starts for kick in JERSEY_KICKS[:4])
        for melody in melodies
        for melody_starts in [{note.start for note in melody.clip.notes}]
        for bar in range(bars)
    ]

    assert mean(start % 4 in JERSEY_KICKS for start in starts) > 0.6  # about 68%
    assert mean(kicks_a_bar) > 2.5  # of the four it can play with, about 2.8


def rest_share(style: Style, bars: int) -> float:
    """The share of the style's notes that stop before the next one starts."""
    melodies = [generate_melody(style, "F#", seed, bars=bars) for seed in SEEDS]
    return mean(b.start > a.end for melody in melodies for a, b in pairwise(melody.clip.notes))


@pytest.mark.parametrize("bars", [4, 8])
def test_jersey_club_stabs_stop_short_more_than_any_style_but_electro(bars: int) -> None:
    jersey_club = rest_share(Style.JERSEY_CLUB, bars)

    assert jersey_club > 0.75  # about 80%
    for style in MELODY_STYLES:
        if style not in {Style.JERSEY_CLUB, Style.ELECTRO}:
            assert jersey_club > rest_share(style, bars)  # boom bap's, the next, is 64%
    assert rest_share(Style.ELECTRO, bars) > jersey_club  # 98%, as a sequencer's gate cuts


@pytest.mark.parametrize("bars", [4, 8])
@pytest.mark.parametrize("style", list(MELODY_STYLES))
def test_a_melody_is_its_length_in_its_key_and_resolves(style: Style, bars: int) -> None:
    for seed in SEEDS:
        melody = generate_melody(style, "F#", seed, bars=bars)
        clip, key = melody.clip, melody.key
        low, high = MELODY_STYLES[style].motif.pitch_range(key)
        low, high = low - VARIATION_ROOM, high + VARIATION_ROOM

        assert clip.length == 4 * bars
        assert clip.time_signature == (4, 4)
        assert all(note.pitch in key for note in clip.notes)
        assert all(low <= note.pitch <= high for note in clip.notes)
        assert all(a.end <= b.start for a, b in pairwise(clip.notes))
        assert all(0 <= note.start < note.end <= clip.length for note in clip.notes)
        # the timing can move the last note a little ahead of the bar
        assert clip.notes[-1].start > clip.length - 4 - F(1, 24)
        assert clip.notes[-1].pitch % 12 in home_pitch_classes(key)


@pytest.mark.parametrize("style", list(MELODY_STYLES))
def test_a_tonic_takes_one_of_the_styles_scales_and_forms(style: Style) -> None:
    melodies = [generate_melody(style, "Bb", seed) for seed in SEEDS]

    assert {melody.key for melody in melodies} == {
        Key("Bb", scale) for scale in MELODY_STYLES[style].scales
    }
    assert {melody.form for melody in melodies} == set(MELODY_STYLES[style].forms)


@pytest.mark.parametrize("style", list(MELODY_STYLES))
def test_a_key_overrides_the_styles_scale(style: Style) -> None:
    for seed in range(20):
        melody = generate_melody(style, Key.parse("C major"), seed)

        assert melody.key == Key.parse("C major")
        assert all(note.pitch in melody.key for note in melody.clip.notes)


def test_a_known_set_of_melodies_comes_out_the_same_in_every_run() -> None:
    # pinned from main before West Coast was added, so that seeding which changes from one
    # run or machine to the next fails, and so does a new style's setting that changes
    # the melodies of the styles before it
    digest = hashlib.sha256()
    styles = (None, Style.BOOM_BAP, Style.TRAP, Style.DRILL, Style.LOFI)
    for style, bars, chords, seed in product(styles, (4, 8), (None, "i VI III VII"), range(5)):
        key = Key.parse("F# minor") if style is None else "F#"
        digest.update(midi_bytes(generate_melody(style, key, seed, bars=bars, chords=chords).clip))

    assert digest.hexdigest() == "7d6b89e05ec6845a73fd150902a54013a315fe4a6fc548481cc690a78e947dcf"


def test_a_known_set_of_the_newer_styles_melodies_comes_out_the_same_in_every_run() -> None:
    # pinned from main after Jersey club was added, once the owner had listened to these
    # five styles, so that a change to shared phrase or rhythm code that moves their notes
    # fails. Such a change needs listening to again before this digest is updated. Ten
    # seeds, not five, as five miss West Coast's largest leap going from 7 to 8 and bounce
    # played legato.
    digest = hashlib.sha256()
    styles = (Style.WEST_COAST, Style.CRUNK, Style.MEMPHIS, Style.BOUNCE, Style.ELECTRO)
    for style, bars, chords, seed in product(styles, (4, 8), (None, "i VI III VII"), range(10)):
        digest.update(midi_bytes(generate_melody(style, "F#", seed, bars=bars, chords=chords).clip))

    assert digest.hexdigest() == "1c591da8434274e75745a72eabfa8c4497c2bbc600ec4a8da9c8b0be929bbc09"


def test_jersey_club_plays_the_six_melodies_picked_by_ear() -> None:
    # Jersey club's rhythm was picked by listening to the six melodies `melody generate
    # --key F# --style jersey-club --bars 8 --seed 1 --count 6` writes with it. A change
    # that moves their notes needs listening to again before this digest is updated.
    digest = hashlib.sha256()
    for seed in range(1, 7):
        digest.update(midi_bytes(generate_melody(Style.JERSEY_CLUB, "F#", seed, bars=8).clip))

    assert digest.hexdigest() == "3af1941fb4869aac42121a9226b19c4983c40a5fceeead39be7060c48108d94a"


def test_the_same_seed_gives_the_same_melody() -> None:
    for style in MELODY_STYLES:
        first = generate_melody(style, "E", 9, bars=8)
        again = generate_melody(style, "E", 9, bars=8)

        assert first == again
        assert midi_bytes(first.clip) == midi_bytes(again.clip)
        assert first != generate_melody(style, "E", 10, bars=8)


@pytest.mark.parametrize("bars", [4, 8])
@pytest.mark.parametrize("chords", [None, "i VI III VII"])
@pytest.mark.parametrize(
    ("style", "step"),
    [
        (Style.TRAP, F(1, 2)),
        (Style.DRILL, F(2, 3)),
        (Style.CRUNK, F(1, 4)),
        (Style.MEMPHIS, F(1, 2)),
        (Style.BOUNCE, F(1, 2)),
        (Style.ELECTRO, F(1, 4)),
        (Style.JERSEY_CLUB, F(1, 4)),
    ],
)
def test_these_styles_start_every_note_on_their_grid(
    style: Style, step: Fraction, bars: int, chords: str | None
) -> None:
    # trap, drill, crunk, electro and Jersey club are straight; Memphis's and bounce's drums
    # swing lightly, which moves only 16ths, and no note of theirs starts on one
    for seed in SEEDS:
        melody = generate_melody(style, "C", seed, bars=bars, chords=chords)

        assert all((note.start / step).denominator == 1 for note in melody.clip.notes)


def swung_16ths(style: Style) -> list[int]:
    """Which 16th of the bar each note of the style's melodies starts on, checking that
    each is on the drums' swung 16ths, give or take the drums' loose timing."""
    feel = STYLE_FEELS[style]
    swung = [swing_time(F(k, 4), feel.swing) for k in range(17)]  # to the next bar's first beat
    loose = feel.timing_spread + F(1, TICKS_PER_BEAT)
    places = []
    for seed in SEEDS:
        for note in generate_melody(style, "A", seed).clip.notes:
            nearest = min(swung, key=lambda time: abs(note.start % 4 - time))

            assert abs(note.start % 4 - nearest) <= loose
            places.append(swung.index(nearest))
    return places


@pytest.mark.parametrize("style", [Style.BOOM_BAP, Style.LOFI, Style.WEST_COAST])
def test_the_swung_styles_play_on_their_drums_swung_grid(style: Style) -> None:
    assert swung_16ths(style)


def test_boom_bap_swings_its_off_beat_16ths() -> None:
    off_beat = [place % 2 for place in swung_16ths(Style.BOOM_BAP)]

    assert sum(off_beat) > 100  # the swung 16ths, which differ from straight ones


@pytest.mark.parametrize("style", [Style.LOFI, Style.WEST_COAST])
def test_lofi_and_west_coast_move_in_8ths_give_or_take_their_loose_timing(style: Style) -> None:
    loose = 2 * STYLE_FEELS[style].timing_spread
    loosened = False
    for seed in SEEDS:
        starts = [note.start for note in generate_melody(style, "A", seed).clip.notes]

        assert all(b - a >= F(1, 2) - loose for a, b in pairwise(starts))
        loosened |= any((start * 2).denominator != 1 for start in starts)
    assert loosened  # off the grid, as the drums are


def test_a_tonic_and_the_key_its_seed_picks_make_the_same_melody() -> None:
    for style in MELODY_STYLES:
        for seed in range(20):
            picked = generate_melody(style, "Eb", seed)

            assert generate_melody(style, picked.key, seed) == picked


def test_a_melody_in_no_style_is_plain_and_straight() -> None:
    melodies = [generate_melody(None, Key.parse("D phrygian"), seed) for seed in SEEDS]

    assert {melody.form for melody in melodies} == set(Form)
    for melody in melodies:
        low, high = DEFAULT.pitch_range(melody.key)
        assert all(note.pitch in melody.key for note in melody.clip.notes)
        assert all(low - VARIATION_ROOM <= note.pitch <= high + VARIATION_ROOM
                   for note in melody.clip.notes)  # fmt: skip
        assert all((note.start * 4).denominator == 1 for note in melody.clip.notes)  # 16ths


def test_settings_replace_the_styles_and_keep_its_feel() -> None:
    settings = replace(MELODY_STYLES[Style.LOFI].motif, octave=5, density=0.9)
    for seed in range(20):
        melody = generate_melody(Style.LOFI, "C", seed, settings=settings)
        notes = melody.clip.notes
        low, high = settings.pitch_range(melody.key)

        assert all(low - VARIATION_ROOM <= note.pitch <= high + VARIATION_ROOM for note in notes)
        assert melody.key.scale in MELODY_STYLES[Style.LOFI].scales
        assert any((note.start * 2).denominator != 1 for note in notes)  # loosened, as lo-fi is
    plain = generate_melody(None, Key.parse("C major"), 3, settings=replace(DEFAULT, octave=5))
    assert min(note.pitch for note in plain.clip.notes) >= DEFAULT.pitch_range(plain.key)[0]


def test_a_tonic_alone_needs_a_style() -> None:
    with pytest.raises(ValueError, match="a tonic alone needs a style to choose its scale; "
                                         "give a key such as 'F# minor'"):  # fmt: skip
        generate_melody(None, "F#", 1)


@pytest.mark.parametrize(
    ("arguments", "error", "message"),
    [
        (("trap", "F#", 1), TypeError, "style must be a Style, such as Style.TRAP, or None"),
        ((Style.TRAP, 6, 1), TypeError, "key must be a Key"),
        ((Style.TRAP, "H", 1), ValueError, "unknown tonic 'H'"),
        ((Style.TRAP, "F#", "1"), TypeError, "seed must be an int"),
    ],
)
def test_bad_arguments_are_refused(
    arguments: tuple[object, object, object], error: type[Exception], message: str
) -> None:
    with pytest.raises(error, match=message):
        generate_melody(*arguments)  # type: ignore[arg-type]  # deliberately wrong types


@pytest.mark.parametrize("bars", [2, 16, True])
def test_a_melody_is_4_or_8_bars(bars: int) -> None:
    with pytest.raises((ValueError, TypeError), match="bars"):
        generate_melody(Style.TRAP, "F#", 1, bars=bars)


def test_settings_must_be_motif_settings() -> None:
    with pytest.raises(TypeError, match="settings must be MotifSettings or None"):
        generate_melody(Style.TRAP, "F#", 1, settings={"octave": 4})  # type: ignore[arg-type]  # deliberately wrong


def test_forms_come_from_the_form_list() -> None:
    assert all(set(style.forms) <= set(Form) for style in MELODY_STYLES.values())


# Over chords


def test_without_chords_a_melody_follows_none() -> None:
    assert generate_melody(Style.TRAP, "F#", 1).chords == ()


@pytest.mark.parametrize("style", list(MELODY_STYLES))
def test_numerals_are_read_in_the_scale_the_seed_picks(style: Style) -> None:
    numerals = parse_progression("i VI III VII")
    progressions = set()
    for seed in range(30):
        melody = generate_melody(style, "F#", seed, chords="i VI III VII")

        assert melody.chords == tuple(numeral.in_key(melody.key) for numeral in numerals)
        progressions.add(" ".join(map(str, melody.chords)))
    # in F# major, VI is D#; every other scale a style picks counts from natural minor
    major = MAJOR in MELODY_STYLES[style].scales
    assert progressions == ({"F#m D A E", "F#m D# A# E#"} if major else {"F#m D A E"})


def test_chords_leave_the_key_and_form_the_seed_picks() -> None:
    for style in MELODY_STYLES:
        for seed in range(20):
            plain = generate_melody(style, "Eb", seed)
            over = generate_melody(style, "Eb", seed, chords="i iv")

            assert (over.key, over.form) == (plain.key, plain.form)
            assert over.clip.length == plain.clip.length


@pytest.mark.parametrize("style", list(MELODY_STYLES))
def test_a_melody_over_chords_ends_on_its_last_chords_root_or_fifth(style: Style) -> None:
    for seed in range(30):
        melody = generate_melody(style, Key.parse("F# minor"), seed, bars=8, chords="i VI iv")
        last = melody.clip.notes[-1]

        assert str(melody.chords[1]) == "D"  # bar 8 has the progression's second chord
        assert last.pitch % 12 in {2, 9}
        assert last.start > melody.clip.length - 4 - F(1, 24)


def test_names_and_numerals_mix_in_a_progression() -> None:
    melody = generate_melody(Style.DRILL, Key.parse("C minor"), 3, chords="i Ab bVII7 G")

    assert " ".join(map(str, melody.chords)) == "Cm Ab Bb7 G"


@pytest.mark.parametrize(
    ("key", "chords", "bars", "message"),
    [
        ("F# minor", "i VI III VII iv", 4, "5 chords do not fit in 4 bars"),
        ("F# minor", "i VI III VII i VI III VII iv", 8, "9 chords do not fit in 8 bars"),
        ("F# minor pentatonic", "Bb", 4, "Bb has none of the notes of F# minor pentatonic"),
        ("F# minor", "", 4, "a progression needs at least one chord"),
    ],
)
def test_chords_that_do_not_fit_the_melody_are_refused(
    key: str, chords: str, bars: int, message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        generate_melody(Style.TRAP, Key.parse(key), 1, bars=bars, chords=chords)
