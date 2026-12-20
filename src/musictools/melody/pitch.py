"""Motif pitch: a weighted walk over the notes of a key.

The walk moves between neighbouring notes of the key within a range, so a step is one
scale note up or down, whatever the scale, and a leap is two or more.
"""

from collections.abc import Sequence
from fractions import Fraction
from random import Random

from musictools.melody.rhythm import is_strong_beat
from musictools.theory import Key

LARGEST_LEAP = 7
"""The widest leap the walk makes, in semitones: a fifth."""

STABLE_PULL = 4
"""How many times likelier the tonic, third or fifth is than another note on beat 1 or 3."""

_OCTAVE = 12
_STABLE_INTERVALS = frozenset({0, 3, 4, 7})  # the tonic, a minor or major third, the fifth


def stable_pitch_classes(key: Key) -> frozenset[int]:
    """The key's tonic, third and fifth, as pitch classes, as far as its scale has them."""
    return frozenset(
        pitch_class
        for interval, pitch_class in zip(key.scale.intervals, key.pitch_classes, strict=True)
        if interval in _STABLE_INTERVALS
    )


def _moves(pitches: Sequence[int], current: int, leaps: float, repeats: float) -> dict[int, float]:
    """Where the walk can go from `current` (an index into `pitches`), and how likely each is.

    A step, a leap and a repeat each have their own chance, shared among the moves of that
    kind that stay in range. When none of the moves with a chance fit, the walk steps.
    """
    steps = [index for index in (current - 1, current + 1) if 0 <= index < len(pitches)]
    jumps = [
        index
        for index, pitch in enumerate(pitches)
        if abs(index - current) > 1 and abs(pitch - pitches[current]) <= LARGEST_LEAP
    ]
    moves = {current: repeats}
    moves |= dict.fromkeys(jumps, leaps / len(jumps)) if jumps else {}
    step = max(0, 1 - leaps - repeats)  # floats summing to 1 can leave a hair below 0
    moves |= dict.fromkeys(steps, step / len(steps))
    if not any(moves.values()):
        return dict.fromkeys(steps, 1.0)
    return moves


def walk(  # noqa: PLR0913  (the range and each chance are separate settings)
    rng: Random,
    key: Key,
    starts: Sequence[Fraction],
    low: int,
    high: int,
    *,
    leaps: float,
    repeats: float,
) -> list[int]:
    """A pitch for each note start, walking over the notes of `key` from `low` to `high`.

    Each move is a repeat with chance `repeats`, a leap (up to a fifth) with chance
    `leaps`, and otherwise a step. A leap is always followed by a step back. On beats 1
    and 3, the tonic, third and fifth are `STABLE_PULL` times likelier than other notes.
    """
    pitches = key.pitches(low, high)
    if len(pitches) < 2:  # noqa: PLR2004  (a walk needs somewhere to step to)
        raise ValueError(f"the range from {low} to {high} holds fewer than 2 notes of {key}")
    stable = stable_pitch_classes(key)
    path: list[int] = []  # indices into pitches
    for start in starts:
        if len(path) > 1 and abs(path[-1] - path[-2]) > 1:  # after a leap, step back
            path.append(path[-1] + (1 if path[-1] < path[-2] else -1))
            continue
        if path:
            moves = _moves(pitches, path[-1], leaps, repeats)
        else:
            moves = dict.fromkeys(range(len(pitches)), 1.0)
        pull = STABLE_PULL if is_strong_beat(start) else 1
        weights = [
            chance * (pull if pitches[index] % _OCTAVE in stable else 1)
            for index, chance in moves.items()
        ]
        path.append(rng.choices(list(moves), weights)[0])
    return [pitches[index] for index in path]
