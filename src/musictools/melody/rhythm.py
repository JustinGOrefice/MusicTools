"""Motif rhythm: where on a grid notes start, and how long they last."""

from collections.abc import Collection, Sequence
from enum import StrEnum
from fractions import Fraction
from random import Random

from musictools.midi import Beats

BEATS_PER_BAR = 4
"""Motifs are in 4/4."""

FEWEST_NOTES = 2
"""The fewest notes `onsets` starts, so that a motif moves however sparse it is."""


class Grid(StrEnum):
    """The grid notes start on.

    8ths and quarter-note triplets suit a half-time feel, as in trap and drill, where the
    beat is felt at half the tempo: there they move as 16ths and 8th-note triplets would
    at the slower tempo.
    """

    SIXTEENTH = "16th"
    TRIPLET = "triplet"  # 8th-note triplets, three to a beat
    EIGHTH = "8th"
    QUARTER_TRIPLET = "quarter-triplet"  # three to two beats

    @property
    def step(self) -> Fraction:
        """One step of the grid, in beats."""
        return _STEPS[self]

    @property
    def steps_per_bar(self) -> int:
        return int(BEATS_PER_BAR / self.step)


_STEPS = {
    Grid.SIXTEENTH: Fraction(1, 4),
    Grid.TRIPLET: Fraction(1, 3),
    Grid.EIGHTH: Fraction(1, 2),
    Grid.QUARTER_TRIPLET: Fraction(2, 3),
}


def metric_strength(position: Fraction) -> Fraction:
    """How strong a place in the beat is: 1 on the beat, 1/2 on the 8th between beats,
    1/3 on a triplet and 1/4 on the 16ths either side of the 8th."""
    return Fraction(1, position.denominator)


def is_strong_beat(position: Fraction) -> bool:
    """Whether a time falls on beat 1 or 3 of a 4/4 bar."""
    return position % 2 == 0


def open_steps(length: Fraction, grid: Grid, starts_on: Collection[Beats] = ()) -> list[Fraction]:
    """The grid's steps in the first `length` beats where a note may start, in time order:
    every step, or if `starts_on` names times, counted in beats from the start of a bar,
    only the steps at those times in each bar."""
    steps = [k * grid.step for k in range(int(length / grid.step))]
    if not starts_on:
        return steps
    return [step for step in steps if step % BEATS_PER_BAR in starts_on]


def onsets(  # noqa: PLR0913  (starts_on is an optional keyword)
    rng: Random,
    bars: int,
    grid: Grid,
    density: float,
    syncopation: float,
    *,
    starts_on: Collection[Beats] = (),
) -> list[Fraction]:
    """Where notes start, in time order: about `density` of the grid's steps, at least two.

    `syncopation` decides which steps. At 0 the beats are favoured over the steps
    between them, at 0.5 every step is as likely, and at 1 the steps off the beat are
    favoured, the weakest most of all.

    If `starts_on` names times, counted in beats from the start of each bar, notes start
    only at those, and `density` is then the share of those steps, of which there must be
    at least two.
    """
    steps = open_steps(Fraction(bars * BEATS_PER_BAR), grid, starts_on)
    count = max(FEWEST_NOTES, sum(rng.random() < density for _ in steps))
    exponent = 1 - 2 * syncopation
    weights = [float(metric_strength(step)) ** exponent for step in steps]
    chosen = []
    for _ in range(count):
        index = rng.choices(range(len(steps)), weights)[0]
        chosen.append(steps.pop(index))
        weights.pop(index)
    return sorted(chosen)


def note_lengths(
    rng: Random, starts: Sequence[Fraction], end: Fraction, grid: Grid, staccato: float
) -> list[Fraction]:
    """How long each note lasts: until the next one starts, or the last until `end`.

    With chance `staccato`, a note is cut short instead, to a random number of grid steps
    that leaves a rest before the next note, or to half a step if the next note is only a
    step away.
    """
    lengths = []
    for start, following in zip(starts, [*starts[1:], end], strict=True):
        gap = following - start
        if rng.random() >= staccato:
            lengths.append(gap)
        elif gap > grid.step:
            lengths.append(rng.randint(1, int(gap / grid.step) - 1) * grid.step)
        else:
            lengths.append(grid.step / 2)
    return lengths
