"""Motif pitch: a weighted walk over the notes of a key.

The walk moves between neighbouring notes of the key within a range, so a step is one
scale note up or down, whatever the scale, and a leap is two or more.
"""

from collections.abc import Sequence
from enum import Enum, auto
from fractions import Fraction
from random import Random

from musictools.melody.rhythm import is_strong_beat
from musictools.melody.settings import MotifSettings
from musictools.theory import Key

STABLE_PULL = 4
"""How many times likelier the tonic, third or fifth is than another note on beat 1 or 3."""

ARPEGGIO_RUN = 3
"""How many times likelier an arpeggio is to carry on the way it was going than to turn."""

_OCTAVE = 12
_MINOR_THIRD = 3
_STABLE_INTERVALS = frozenset({0, 3, 4, 7})  # the tonic, a minor or major third, the fifth
_SEVENTHS = frozenset({10, 11})


class _Move(Enum):
    REPEAT = auto()
    LEAP = auto()
    STEP = auto()
    ARPEGGIO = auto()


def _with_intervals(key: Key, intervals: frozenset[int]) -> frozenset[int]:
    return frozenset(
        pitch_class
        for interval, pitch_class in zip(key.scale.intervals, key.pitch_classes, strict=True)
        if interval in intervals
    )


def stable_pitch_classes(key: Key) -> frozenset[int]:
    """The key's tonic, third and fifth, as pitch classes, as far as its scale has them."""
    return _with_intervals(key, _STABLE_INTERVALS)


def chord_pitch_classes(key: Key) -> frozenset[int]:
    """The key's tonic, third, fifth and seventh, as far as its scale has them: the notes
    an arpeggio moves between."""
    return _with_intervals(key, _STABLE_INTERVALS | _SEVENTHS)


def _arpeggio(
    pitches: Sequence[int], current: int, chord: frozenset[int], heading: int
) -> list[tuple[int, float]]:
    """The nearest chord tone at least a minor third above and below `current`, each with
    its share of the arpeggio's chance, the one in the `heading` direction (1 up, -1
    down) the larger. Skipping nearer chord tones, such as the seventh a step below the
    tonic, keeps an arpeggio moving by thirds or more."""
    here = pitches[current]
    tones = [i for i, pitch in enumerate(pitches) if pitch % _OCTAVE in chord]
    below = [i for i in tones if pitches[i] <= here - _MINOR_THIRD]
    above = [i for i in tones if pitches[i] >= here + _MINOR_THIRD]
    targets = ([(below[-1], -1)] if below else []) + ([(above[0], 1)] if above else [])
    weights = [ARPEGGIO_RUN if direction == heading else 1 for _, direction in targets]
    return [(i, w / sum(weights)) for (i, _), w in zip(targets, weights, strict=True)]


def _moves(
    pitches: Sequence[int],
    current: int,
    settings: MotifSettings,
    chord: frozenset[int],
    heading: int,
) -> list[tuple[int, _Move, float]]:
    """Where the walk can go from `current` (an index into `pitches`), how, and how likely.

    Each kind of move has its own chance, shared among the moves of that kind that stay
    in range. When none of the moves with a chance fit, the walk steps.
    """
    steps = [index for index in (current - 1, current + 1) if 0 <= index < len(pitches)]
    jumps = [
        index
        for index, pitch in enumerate(pitches)
        if abs(index - current) > 1 and abs(pitch - pitches[current]) <= settings.largest_leap
    ]
    moves = [(current, _Move.REPEAT, settings.repeats)]
    moves += [(index, _Move.LEAP, settings.leaps / len(jumps)) for index in jumps]
    # floats summing to 1 can leave a hair below 0
    step = max(0, 1 - settings.leaps - settings.repeats - settings.arpeggio)
    moves += [(index, _Move.STEP, step / len(steps)) for index in steps]
    moves += [
        (index, _Move.ARPEGGIO, settings.arpeggio * share)
        for index, share in _arpeggio(pitches, current, chord, heading)
    ]
    if not any(chance for _, _, chance in moves):
        return [(index, _Move.STEP, 1.0) for index in steps]
    return moves


def walk(  # noqa: PLR0913  (after and harmony are separate, optional keywords)
    rng: Random,
    key: Key,
    starts: Sequence[Fraction],
    settings: MotifSettings,
    *,
    after: int | None = None,
    harmony: Sequence[frozenset[int]] | None = None,
) -> list[int]:
    """A pitch for each note start, walking over the notes of `key` in the settings' range.

    Each move is a repeat, a leap (up to `largest_leap`) or a move to the next chord tone
    with the settings' chances, and otherwise a step. A leap is always followed by a step
    back; an arpeggio tends to carry on the way it was going. On beats 1 and 3, the
    tonic, third and fifth are `STABLE_PULL` times likelier than other notes.

    With `after`, a pitch in the range, the walk carries on from it, as if it were the
    note before the first.

    With `harmony`, the pitch classes of the chord under each note, one set for each
    start, the walk follows the chords: on beats 1 and 3 it favours the chord's notes
    instead of the key's tonic, third and fifth, and its arpeggios move between them.
    """
    low, high = settings.pitch_range(key)
    pitches = key.pitches(low, high)
    if after is not None and after not in pitches:
        raise ValueError(f"the walk can only carry on from a note of {key} from {low} to {high}")
    if harmony is not None and len(harmony) != len(starts):
        raise ValueError(f"harmony needs a chord for each of {len(starts)} starts")
    stable = stable_pitch_classes(key)
    chord = chord_pitch_classes(key)
    path = [] if after is None else [pitches.index(after)]  # indices into pitches
    kinds: list[_Move | None] = [None] * len(path)
    for number, start in enumerate(starts):
        if harmony is not None:
            stable = chord = harmony[number]
        heading = path[-1] - path[-2] if len(path) > 1 else 0
        if kinds[-1:] == [_Move.LEAP]:  # after a leap, step back
            path.append(path[-1] - (1 if heading > 0 else -1))
            kinds.append(_Move.STEP)
            continue
        if path:
            sign = (heading > 0) - (heading < 0) if kinds[-1] is _Move.ARPEGGIO else 0
            moves = _moves(pitches, path[-1], settings, chord, sign)
        else:
            moves = [(index, _Move.STEP, 1.0) for index in range(len(pitches))]
        pull = STABLE_PULL if is_strong_beat(start) else 1
        weights = [
            chance * (pull if pitches[index] % _OCTAVE in stable else 1)
            for index, _, chance in moves
        ]
        index, kind, _ = rng.choices(moves, weights)[0]
        path.append(index)
        kinds.append(kind)
    return [pitches[index] for index in path[len(path) - len(starts) :]]
