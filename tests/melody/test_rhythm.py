from fractions import Fraction
from itertools import pairwise
from random import Random
from statistics import mean

import pytest

from musictools.melody import Grid, note_lengths, onsets
from musictools.melody.rhythm import is_strong_beat, metric_strength, open_steps

F = Fraction
SEEDS = range(300)
JERSEY_CLUB = (0, F(1, 2), 1, F(3, 2), 2, F(11, 4))  # where its stabs start in each bar


@pytest.mark.parametrize(
    ("grid", "step", "per_bar"),
    [
        (Grid.SIXTEENTH, F(1, 4), 16),
        (Grid.TRIPLET, F(1, 3), 12),
        (Grid.EIGHTH, F(1, 2), 8),
        (Grid.QUARTER_TRIPLET, F(2, 3), 6),
    ],
)
def test_grid_steps(grid: Grid, step: Fraction, per_bar: int) -> None:
    assert grid.step == step
    assert grid.steps_per_bar == per_bar


def test_grids_are_named() -> None:
    assert [Grid("8th"), Grid("16th"), Grid("triplet"), Grid("quarter-triplet")] == [
        Grid.EIGHTH,
        Grid.SIXTEENTH,
        Grid.TRIPLET,
        Grid.QUARTER_TRIPLET,
    ]


@pytest.mark.parametrize(
    ("position", "strength"),
    [(0, 1), (5, 1), (F(1, 2), F(1, 2)), (F(9, 2), F(1, 2)), (F(1, 4), F(1, 4)),
     (F(3, 4), F(1, 4)), (F(1, 3), F(1, 3)), (F(8, 3), F(1, 3))],
)  # fmt: skip
def test_metric_strength(position: Fraction, strength: Fraction) -> None:
    assert metric_strength(F(position)) == strength


def test_strong_beats_are_1_and_3() -> None:
    assert [is_strong_beat(F(beat)) for beat in range(8)] == [True, False] * 4
    assert not is_strong_beat(F(1, 4))
    assert not is_strong_beat(F(8, 3))


@pytest.mark.parametrize("grid", list(Grid))
@pytest.mark.parametrize("bars", [1, 2])
def test_onsets_are_on_the_grid_in_order_and_inside_the_bars(grid: Grid, bars: int) -> None:
    for seed in SEEDS:
        starts = onsets(Random(seed), bars, grid, 0.5, 0.5)

        assert starts
        assert all(a < b for a, b in pairwise(starts))
        assert all(0 <= start < 4 * bars for start in starts)
        assert all((start / grid.step).denominator == 1 for start in starts)


@pytest.mark.parametrize("grid", list(Grid))
def test_full_density_starts_a_note_on_every_step(grid: Grid) -> None:
    starts = onsets(Random(1), 2, grid, 1, 0.3)

    assert starts == [k * grid.step for k in range(2 * grid.steps_per_bar)]


@pytest.mark.parametrize("grid", list(Grid))
def test_the_lowest_density_still_starts_two_notes(grid: Grid) -> None:
    counts = [len(onsets(Random(seed), 1, grid, 1e-9, 0.5)) for seed in SEEDS]

    assert set(counts) == {2}


@pytest.mark.parametrize("density", [0.25, 0.5, 0.75])
def test_density_is_the_share_of_steps_with_a_note(density: float) -> None:
    counts = [len(onsets(Random(seed), 2, Grid.SIXTEENTH, density, 0.3)) for seed in SEEDS]

    assert mean(counts) == pytest.approx(32 * density, abs=0.5)


def test_open_steps_keep_only_the_times_named_in_every_bar() -> None:
    assert open_steps(F(8), Grid.SIXTEENTH, JERSEY_CLUB) == [
        *JERSEY_CLUB,
        *(4 + time for time in JERSEY_CLUB),
    ]
    assert open_steps(F(4), Grid.EIGHTH, (0, F(1, 2), 3)) == [0, F(1, 2), 3]
    assert open_steps(F(4), Grid.EIGHTH) == [F(k, 2) for k in range(8)]


@pytest.mark.parametrize("grid", list(Grid))
@pytest.mark.parametrize("bars", [1, 2])
def test_onsets_start_only_at_the_times_named(grid: Grid, bars: int) -> None:
    named = tuple(k * grid.step for k in range(0, grid.steps_per_bar, 2))  # every other step
    for seed in SEEDS:
        starts = onsets(Random(seed), bars, grid, 0.5, 0.5, starts_on=named)

        assert len(starts) >= 2
        assert all(a < b for a, b in pairwise(starts))
        assert all(start % 4 in named for start in starts)


def test_full_density_starts_a_note_at_every_time_named() -> None:
    assert onsets(Random(1), 1, Grid.SIXTEENTH, 1, 0.35, starts_on=JERSEY_CLUB) == list(JERSEY_CLUB)


@pytest.mark.parametrize("density", [0.25, 0.5, 0.75])
def test_density_is_then_the_share_of_the_times_named(density: float) -> None:
    counts = [
        len(onsets(Random(seed), 2, Grid.SIXTEENTH, density, 0.3, starts_on=JERSEY_CLUB))
        for seed in SEEDS
    ]

    assert mean(counts) == pytest.approx(12 * density, abs=0.5)  # 6 times in each bar


def test_the_lowest_density_takes_the_only_two_times_named() -> None:
    for seed in range(20):
        starts = onsets(Random(seed), 1, Grid.EIGHTH, 1e-9, 0.5, starts_on=(F(1, 2), F(5, 2)))

        assert starts == [F(1, 2), F(5, 2)]


@pytest.mark.parametrize("grid", list(Grid))
def test_naming_every_step_changes_nothing(grid: Grid) -> None:
    every = tuple(k * grid.step for k in range(grid.steps_per_bar))
    for seed in range(50):
        assert onsets(Random(seed), 2, grid, 0.4, 0.3, starts_on=every) == onsets(
            Random(seed), 2, grid, 0.4, 0.3
        )


def on_the_beat(syncopation: float, grid: Grid) -> float:
    starts = [start for seed in SEEDS for start in onsets(Random(seed), 1, grid, 0.3, syncopation)]
    return sum(start.denominator == 1 for start in starts) / len(starts)


@pytest.mark.parametrize("grid", list(Grid))
def test_syncopation_moves_notes_off_the_beat(grid: Grid) -> None:
    steps = [k * grid.step for k in range(grid.steps_per_bar)]
    even = sum(step.denominator == 1 for step in steps) / len(steps)  # the share on the beat

    assert on_the_beat(0, grid) > even + 0.08
    assert on_the_beat(0.5, grid) == pytest.approx(even, abs=0.03)
    assert on_the_beat(1, grid) < even - 0.08


def test_lengths_without_staccato_run_to_the_next_note() -> None:
    starts = [F(0), F(1, 4), F(2), F(7, 2)]

    lengths = note_lengths(Random(1), starts, F(4), Grid.SIXTEENTH, 0)

    assert lengths == [F(1, 4), F(7, 4), F(3, 2), F(1, 2)]


@pytest.mark.parametrize("grid", list(Grid))
def test_staccato_notes_end_before_the_next(grid: Grid) -> None:
    for seed in SEEDS:
        rng = Random(seed)
        starts = onsets(rng, 2, grid, 0.4, 0.3)
        lengths = note_lengths(rng, starts, F(8), grid, 1)
        follows = [*starts[1:], F(8)]

        for start, length, following in zip(starts, lengths, follows, strict=True):
            assert 0 < start + length < following
            if following - start > grid.step:
                assert (length / grid.step).denominator == 1  # whole steps, leaving a rest
            else:
                assert length == grid.step / 2


def test_staccato_is_the_chance_a_note_is_cut_short() -> None:
    starts = [F(k, 4) for k in range(0, 16, 2)]  # a note on every 8th
    cut = [
        length < F(1, 2)
        for seed in SEEDS
        for length in note_lengths(Random(seed), starts, F(4), Grid.SIXTEENTH, 0.3)
    ]

    assert mean(cut) == pytest.approx(0.3, abs=0.03)
