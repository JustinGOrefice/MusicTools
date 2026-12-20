"""Feel for any timed notes: swing, and small random changes to velocity and timing.

The drum transforms build on these, and melodies use them directly, so drums and melody
can swing by the same amount. Randomness always comes from a `random.Random` passed in,
so the same seed gives the same result.
"""

from collections.abc import Iterable
from fractions import Fraction
from random import Random

from musictools.midi import TICKS_PER_BEAT, Beats, Note

SIXTEENTH = Fraction(1, 4)
EIGHTH = Fraction(1, 2)
"""The note values swing can apply to, in beats."""

STRAIGHT = 50
MAX_SWING = 75
_SWING_STEPS = 48  # an MPC's 96-tick beat holds 48 ticks per pair of 16ths
_PERCENT = 100
_LOWEST_VELOCITY, _HIGHEST_VELOCITY = 1, 127


def _check_swing(amount: int, unit: Fraction) -> Fraction:
    if isinstance(amount, bool) or not isinstance(amount, int):
        raise TypeError(f"swing must be an int percentage, not {amount!r}")
    if not STRAIGHT <= amount <= MAX_SWING:
        raise ValueError(f"swing must be from {STRAIGHT} to {MAX_SWING}, not {amount}")
    if unit not in {SIXTEENTH, EIGHTH}:
        raise ValueError(f"swing applies to 16ths (1/4 beat) or 8ths (1/2 beat), not {unit}")
    return Fraction(round(Fraction(amount * _SWING_STEPS, _PERCENT)), _SWING_STEPS)


def swing_time(position: Beats, amount: int, unit: Fraction = SIXTEENTH) -> Fraction:
    """Where a time lands once swung, as on an MPC.

    Time is taken in pairs of `unit` notes. The second note of each pair moves to
    `amount` percent of the way through the pair: 50 is straight, 66 is triplet swing
    and 75 is a dotted feel. Everything between moves in proportion, so a roll or a
    triplet swings smoothly and no two times cross. Amounts are rounded to 1/48 of the
    pair, the MPC's resolution, which puts 66 exactly on the triplet.
    """
    ratio = _check_swing(amount, unit)
    pair = 2 * unit
    pairs, offset = divmod(Fraction(position), pair)
    if offset < unit:
        swung = offset * 2 * ratio
    else:
        swung = ratio * pair + (offset - unit) * 2 * (1 - ratio)
    return pairs * pair + swung


def swing_notes(notes: Iterable[Note], amount: int, unit: Fraction = SIXTEENTH) -> list[Note]:
    """Swing every note's start and end, so it keeps its place within the groove."""
    swung = []
    for note in notes:
        start = swing_time(note.start, amount, unit)
        end = swing_time(note.end, amount, unit)
        swung.append(Note(note.pitch, start, end - start, note.velocity))
    return swung


def vary_velocity(velocity: int, rng: Random, spread: int) -> int:
    """A velocity moved at random by up to `spread` either way, kept within 1 to 127."""
    if spread < 0:
        raise ValueError(f"spread must not be negative, not {spread}")
    varied = velocity + rng.randint(-spread, spread)
    return max(_LOWEST_VELOCITY, min(_HIGHEST_VELOCITY, varied))


def random_offset(rng: Random, spread: Fraction) -> Fraction:
    """A random shift of up to `spread` beats either way, in whole MIDI ticks."""
    if spread < 0:
        raise ValueError(f"spread must not be negative, not {spread}")
    ticks = int(spread * TICKS_PER_BEAT)
    return Fraction(rng.randint(-ticks, ticks), TICKS_PER_BEAT)


def humanize_notes(
    notes: Iterable[Note],
    rng: Random,
    *,
    velocity_spread: int = 0,
    timing_spread: Fraction = Fraction(0),
    length: Beats | None = None,
) -> list[Note]:
    """Nudge each note's velocity and start a little at random, as a player would.

    Notes keep their length. A start never moves before 0, nor, given the clip's
    `length`, to or past its end.
    """
    last = None if length is None else Fraction(length) - Fraction(1, TICKS_PER_BEAT)
    varied = []
    for note in notes:
        start = max(Fraction(0), note.start + random_offset(rng, timing_spread))
        if last is not None:
            start = min(start, max(note.start, last))
        velocity = vary_velocity(note.velocity, rng, velocity_spread)
        varied.append(Note(note.pitch, start, note.duration, velocity))
    return varied
