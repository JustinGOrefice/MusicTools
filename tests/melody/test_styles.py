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


def test_trap_is_sparse_high_and_repeats_notes() -> None:
    trap, boom_bap = MELODY_STYLES[Style.TRAP].motif, MELODY_STYLES[Style.BOOM_BAP].motif

    assert trap.octave > boom_bap.octave
    assert trap.density < boom_bap.density
    assert trap.repeats > DEFAULT.repeats


def test_drill_leaps_wider_on_triplets() -> None:
    drill = MELODY_STYLES[Style.DRILL].motif

    assert drill.grid is Grid.TRIPLET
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


@pytest.mark.parametrize(("style", "step"), [(Style.TRAP, F(1, 4)), (Style.DRILL, F(1, 3))])
def test_trap_and_drill_are_straight_and_on_the_grid(style: Style, step: Fraction) -> None:
    for seed in SEEDS:
        starts = [note.start for note in generate_melody(style, "C", seed).clip.notes]

        assert all((start / step).denominator == 1 for start in starts)


@pytest.mark.parametrize("style", [Style.BOOM_BAP, Style.LOFI])
def test_boom_bap_and_lofi_swing_with_their_drums(style: Style) -> None:
    feel = STYLE_FEELS[style]
    swung = [swing_time(F(k, 4), feel.swing) for k in range(17)]  # to the next bar's first beat
    loose = feel.timing_spread + F(1, TICKS_PER_BEAT)
    off_beat_16ths = 0
    for seed in SEEDS:
        for note in generate_melody(style, "A", seed).clip.notes:
            nearest = min(swung, key=lambda time: abs(note.start % 4 - time))

            assert abs(note.start % 4 - nearest) <= loose
            off_beat_16ths += swung.index(nearest) % 2
    assert off_beat_16ths > 100  # the swung 16ths, which differ from straight ones


@pytest.mark.parametrize(
    ("arguments", "error", "message"),
    [
        (("trap", "F#", 1), TypeError, "style must be a Style"),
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


def test_forms_come_from_the_form_list() -> None:
    assert all(set(style.forms) <= set(Form) for style in MELODY_STYLES.values())
