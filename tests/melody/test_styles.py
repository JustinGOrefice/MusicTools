from dataclasses import replace
from fractions import Fraction
from itertools import pairwise

import pytest

from musictools.drums import STYLE_FEELS, Style
from musictools.feel import swing_time
from musictools.melody import (
    MELODY_STYLES,
    Form,
    Grid,
    MotifSettings,
    generate_melody,
    home_pitch_classes,
)
from musictools.melody.phrase import VARIATION_ROOM
from musictools.midi import TICKS_PER_BEAT, midi_bytes
from musictools.theory import (
    DORIAN,
    HARMONIC_MINOR,
    MAJOR,
    MINOR_PENTATONIC,
    NATURAL_MINOR,
    PHRYGIAN,
    Key,
)

F = Fraction
SEEDS = range(60)
DEFAULT = MotifSettings()


def test_every_style_has_melody_settings() -> None:
    assert set(MELODY_STYLES) == set(Style)


@pytest.mark.parametrize(
    ("style", "scales"),
    [
        (Style.TRAP, {HARMONIC_MINOR, PHRYGIAN}),
        (Style.BOOM_BAP, {DORIAN, MINOR_PENTATONIC}),
        (Style.DRILL, {NATURAL_MINOR, HARMONIC_MINOR}),
        (Style.LOFI, {DORIAN, MAJOR}),
    ],
)
def test_each_style_has_its_scales(style: Style, scales: set[object]) -> None:
    assert set(MELODY_STYLES[style].scales) == scales


def notes_a_bar(settings: MotifSettings) -> float:
    return settings.density * settings.grid.steps_per_bar


def test_trap_is_sparse_high_and_repeats_notes() -> None:
    trap, boom_bap = MELODY_STYLES[Style.TRAP].motif, MELODY_STYLES[Style.BOOM_BAP].motif

    assert trap.octave > boom_bap.octave
    assert notes_a_bar(trap) < notes_a_bar(boom_bap)
    assert trap.repeats > DEFAULT.repeats


@pytest.mark.parametrize(
    ("style", "grid"),
    [(Style.TRAP, Grid.EIGHTH), (Style.DRILL, Grid.QUARTER_TRIPLET), (Style.LOFI, Grid.EIGHTH)],
)
def test_trap_drill_and_lofi_move_slower_than_boom_bap(style: Style, grid: Grid) -> None:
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


@pytest.mark.parametrize("bars", [4, 8])
@pytest.mark.parametrize("style", list(Style))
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


@pytest.mark.parametrize("style", list(Style))
def test_a_tonic_takes_one_of_the_styles_scales_and_forms(style: Style) -> None:
    melodies = [generate_melody(style, "Bb", seed) for seed in SEEDS]

    assert {melody.key for melody in melodies} == {
        Key("Bb", scale) for scale in MELODY_STYLES[style].scales
    }
    assert {melody.form for melody in melodies} == set(MELODY_STYLES[style].forms)


@pytest.mark.parametrize("style", list(Style))
def test_a_key_overrides_the_styles_scale(style: Style) -> None:
    for seed in range(20):
        melody = generate_melody(style, Key.parse("C major"), seed)

        assert melody.key == Key.parse("C major")
        assert all(note.pitch in melody.key for note in melody.clip.notes)


def test_the_same_seed_gives_the_same_melody() -> None:
    for style in Style:
        first = generate_melody(style, "E", 9, bars=8)
        again = generate_melody(style, "E", 9, bars=8)

        assert first == again
        assert midi_bytes(first.clip) == midi_bytes(again.clip)
        assert first != generate_melody(style, "E", 10, bars=8)


@pytest.mark.parametrize(("style", "step"), [(Style.TRAP, F(1, 2)), (Style.DRILL, F(2, 3))])
def test_trap_and_drill_are_straight_and_on_the_grid(style: Style, step: Fraction) -> None:
    for seed in SEEDS:
        starts = [note.start for note in generate_melody(style, "C", seed).clip.notes]

        assert all((start / step).denominator == 1 for start in starts)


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


@pytest.mark.parametrize("style", [Style.BOOM_BAP, Style.LOFI])
def test_boom_bap_and_lofi_play_on_their_drums_swung_grid(style: Style) -> None:
    assert swung_16ths(style)


def test_boom_bap_swings_its_off_beat_16ths() -> None:
    off_beat = [place % 2 for place in swung_16ths(Style.BOOM_BAP)]

    assert sum(off_beat) > 100  # the swung 16ths, which differ from straight ones


def test_lofi_moves_in_8ths_give_or_take_its_loose_timing() -> None:
    loose = 2 * STYLE_FEELS[Style.LOFI].timing_spread
    for seed in SEEDS:
        starts = [note.start for note in generate_melody(Style.LOFI, "A", seed).clip.notes]

        assert all(b - a >= F(1, 2) - loose for a, b in pairwise(starts))


def test_a_tonic_and_the_key_its_seed_picks_make_the_same_melody() -> None:
    for style in Style:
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
