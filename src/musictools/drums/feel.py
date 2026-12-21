"""Feel for drum patterns: swing, dynamics, timing, hat rolls and fills.

Each transform takes a pattern and returns a new one, and draws any randomness from the
`random.Random` it is given. `apply_feel` runs them all, in a fixed order, from a seed:
the same seed and settings always give the same pattern.
"""

import random
from dataclasses import dataclass, replace
from fractions import Fraction
from random import Random

from musictools.drums.pattern import (
    ACCENT,
    BEATS_PER_BAR,
    GHOST,
    NORMAL,
    DrumPattern,
    Hit,
    Instrument,
    repeat,
)
from musictools.drums.presets import Preset, Style
from musictools.feel import (
    SIXTEENTH,
    STRAIGHT,
    random_offset,
    swing_time,
    vary_velocity,
)
from musictools.midi import TICKS_PER_BEAT

_ACCENT_FROM = 115  # the same buckets the step-notation formatter prints
_GHOST_UP_TO = 75
_ANCHORS = {Instrument.KICK, Instrument.SNARE, Instrument.CLAP}
_BACKBEATS = (Instrument.SNARE, Instrument.CLAP, Instrument.RIM)
_ROLL_STEPS = (Fraction(1, 8), Fraction(1, 6), Fraction(1, 12))  # 32nds and two triplets
_LONGEST_ROLL = Fraction(1, 2)
_FEWEST_ROLL_HITS = 2
_PHRASE = 4  # bars to a phrase: the last bar of each gets a fill


def _rebuild(pattern: DrumPattern, tracks: dict[Instrument, list[Hit]]) -> DrumPattern:
    return DrumPattern(pattern.bars, tracks)


def swing(pattern: DrumPattern, amount: int, unit: Fraction = SIXTEENTH) -> DrumPattern:
    """Swing every hit; see `musictools.feel.swing_time`. 50 leaves the pattern as it is."""
    return _rebuild(
        pattern,
        {
            instrument: [Hit(swing_time(h.position, amount, unit), h.velocity) for h in hits]
            for instrument, hits in pattern.tracks
        },
    )


LEVELS = (GHOST, NORMAL, ACCENT)
"""The velocities of a ghost note, an ordinary hit and an accent, as step notation writes them."""


def dynamics(
    pattern: DrumPattern,
    rng: Random,
    *,
    levels: tuple[int, int, int] = LEVELS,
    spread: int = 0,
) -> DrumPattern:
    """Set each hit to its ghost, normal or accent level, then vary it by up to `spread`.

    `levels` gives the three velocities. A hit counts as a ghost up to velocity 75 and as
    an accent from 115, the same buckets step notation prints.
    """
    for velocity in levels:
        if not 1 <= velocity <= 127:  # noqa: PLR2004  (the MIDI velocity range)
            raise ValueError(f"levels must be velocities from 1 to 127, not {levels}")
    ghost, normal, accent = levels

    def level(velocity: int) -> int:
        if velocity >= _ACCENT_FROM:
            return accent
        return ghost if velocity <= _GHOST_UP_TO else normal

    return _rebuild(
        pattern,
        {
            instrument: [
                Hit(h.position, vary_velocity(level(h.velocity), rng, spread)) for h in hits
            ]
            for instrument, hits in pattern.tracks
        },
    )


def _nudged(
    hits: tuple[Hit, ...], rng: Random, spread: Fraction, end: Fraction, *, anchored: bool
) -> list[Hit]:
    """Move each hit by up to `spread`, but less than a third of the way to a neighbour.

    With `anchored`, hits on the beat stay put, and still bound the hits beside them.
    """
    moved = []
    last_tick = end - Fraction(1, TICKS_PER_BEAT)
    for index, hit in enumerate(hits):
        if anchored and hit.position.denominator == 1:
            moved.append(hit)
            continue
        before = hits[index - 1].position if index else None
        after = hits[index + 1].position if index + 1 < len(hits) else None
        low = Fraction(0) if before is None else hit.position - (hit.position - before) / 3
        high = last_tick if after is None else hit.position + (after - hit.position) / 3
        position = hit.position + random_offset(rng, spread)
        moved.append(Hit(min(max(position, low), max(high, hit.position)), hit.velocity))
    return moved


def nudge(pattern: DrumPattern, rng: Random, spread: Fraction) -> DrumPattern:
    """Move hits off the grid by up to `spread` beats, as a player would.

    Kick, snare and clap hits on the beat stay where they are, to anchor the groove. No
    hit moves past a neighbour on its instrument, before the start or past the end.
    """
    return _rebuild(
        pattern,
        {
            instrument: _nudged(hits, rng, spread, pattern.length, anchored=instrument in _ANCHORS)
            for instrument, hits in pattern.tracks
        },
    )


def _roll(hit: Hit, gap: Fraction, rng: Random) -> list[Hit]:
    """Split one hat hit into a roll filling `gap`, quiet at first and rising to the hit."""
    steps = [
        step
        for step in _ROLL_STEPS
        if (gap / step).denominator == 1 and gap / step >= _FEWEST_ROLL_HITS
    ]
    if not steps:
        return [hit]
    step = rng.choice(steps)
    count = int(gap / step)
    hits = [hit]
    for index in range(1, count):
        loudness = Fraction(1, 2) + Fraction(index, 2 * (count - 1))
        velocity = max(1, round(hit.velocity * loudness))
        hits.append(Hit(hit.position + index * step, velocity))
    return hits


def rolls(pattern: DrumPattern, rng: Random, density: float) -> DrumPattern:
    """Turn about `density` (0 to 1) of the closed-hat hits into 32nd or triplet rolls.

    A roll fills the time to the next hat hit, closed or open, up to half a beat, and gets
    louder as it goes. Ending at an open hat keeps the roll from cutting the open hat off.
    """
    if not 0 <= density <= 1:
        raise ValueError(f"density must be from 0 to 1, not {density}")
    hats = pattern.hits(Instrument.CLOSED_HAT)
    if not hats:
        return pattern
    stops = sorted({h.position for h in (*hats, *pattern.hits(Instrument.OPEN_HAT))})
    rolled: list[Hit] = []
    for hit in hats:
        following = next((p for p in stops if p > hit.position), pattern.length)
        gap = min(following - hit.position, _LONGEST_ROLL)
        rolled += _roll(hit, gap, rng) if rng.random() < density else [hit]
    tracks = {instrument: list(hits) for instrument, hits in pattern.tracks}
    tracks[Instrument.CLOSED_HAT] = rolled
    return _rebuild(pattern, tracks)


def _snare_run(tracks: dict[Instrument, list[Hit]], start: Fraction) -> None:
    """Add backbeat hits on the last three 16ths of the bar, ghost to accent."""
    drum = next((d for d in _BACKBEATS if tracks.get(d)), Instrument.SNARE)
    taken = {hit.position for hit in tracks.get(drum, [])}
    last_beat = start + BEATS_PER_BAR - 1
    levels = ((1, GHOST), (2, NORMAL), (3, ACCENT))
    run = [Hit(last_beat + Fraction(k, 4), velocity) for k, velocity in levels]
    tracks[drum] = [*tracks.get(drum, []), *(h for h in run if h.position not in taken)]


def _drop_kick(tracks: dict[Instrument, list[Hit]], start: Fraction) -> None:
    """Take the kicks out of the second half of the bar, to make room before the next."""
    kicks = tracks.get(Instrument.KICK, [])
    tracks[Instrument.KICK] = [h for h in kicks if not start + 2 <= h.position < start + 4]


def _open_hat(tracks: dict[Instrument, list[Hit]], start: Fraction) -> None:
    """Open the last closed hat of the bar."""
    hats = [h for h in tracks.get(Instrument.CLOSED_HAT, []) if start <= h.position < start + 4]
    if not hats:
        return
    last = hats[-1]
    tracks[Instrument.CLOSED_HAT] = [h for h in tracks[Instrument.CLOSED_HAT] if h != last]
    opens = [h for h in tracks.get(Instrument.OPEN_HAT, []) if h.position != last.position]
    tracks[Instrument.OPEN_HAT] = [*opens, last]


_FILLS = (_snare_run, _drop_kick, _open_hat)


def fill(pattern: DrumPattern, bar: int, rng: Random) -> DrumPattern:
    """Vary one bar (counted from 0) with one or two of: a snare run, a dropped kick, an
    open hat. Which, and how many, the seed decides."""
    if not 0 <= bar < pattern.bars:
        raise ValueError(f"bar must be from 0 to {pattern.bars - 1}, not {bar}")
    tracks = {instrument: list(hits) for instrument, hits in pattern.tracks}
    start = Fraction(bar * BEATS_PER_BAR)
    for change in sorted(rng.sample(_FILLS, rng.randint(1, 2)), key=_FILLS.index):
        change(tracks, start)
    return _rebuild(pattern, tracks)


def extend(pattern: DrumPattern, bars: int, rng: Random, *, fills: bool = True) -> DrumPattern:
    """Loop a pattern out to `bars`, filling the last bar of each 4-bar phrase.

    Only bars the loop added are filled, so a pattern is never changed at its own
    length: a 2-bar preset extended to 2 bars comes back as it was.
    """
    longer = repeat(pattern, bars)
    if not fills:
        return longer
    for bar in range(_PHRASE - 1, bars, _PHRASE):
        if bar >= pattern.bars:
            longer = fill(longer, bar, rng)
    return longer


@dataclass(frozen=True, slots=True)
class Feel:
    """How a style is played: the settings `apply_feel` uses."""

    swing: int = STRAIGHT
    swing_unit: Fraction = SIXTEENTH
    levels: tuple[int, int, int] = LEVELS
    velocity_spread: int = 0
    timing_spread: Fraction = Fraction(0)
    rolls: float = 0.0
    fills: bool = True


STYLE_FEELS = {
    Style.BOOM_BAP: Feel(swing=58, velocity_spread=8, timing_spread=Fraction(1, 96)),
    Style.TRAP: Feel(velocity_spread=6, rolls=0.25),
    Style.DRILL: Feel(velocity_spread=6, rolls=0.15),
    Style.LOFI: Feel(
        swing=62, levels=(40, 85, 105), velocity_spread=10, timing_spread=Fraction(1, 48)
    ),
    Style.WEST_COAST: Feel(swing=56, velocity_spread=8, timing_spread=Fraction(1, 96)),
    Style.CRUNK: Feel(velocity_spread=4, rolls=0.1),
    Style.MEMPHIS: Feel(swing=54, velocity_spread=8, rolls=0.08),
    Style.BOUNCE: Feel(swing=54, velocity_spread=6),
    Style.ELECTRO: Feel(levels=(NORMAL, NORMAL, ACCENT)),  # a fill's ghost plays normal
    Style.JERSEY_CLUB: Feel(velocity_spread=6, rolls=0.05, fills=False),
}
"""Each style's default feel: boom bap and lo-fi swung (lo-fi softer and looser), trap and
drill straight, tight and with hat rolls.

West Coast swings lightly and a little loose; crunk is straight and tight with a few
rolls; Memphis is lightly swung and tight, with fewer rolls than trap; bounce has only a
hint of swing and writes its rolls into the pattern; electro is the 808 itself, straight
and at two levels, normal and accent, even in its fills; Jersey club is straight and has
no fills, which could drop three of the five kicks that make it."""


def apply_feel(pattern: DrumPattern, feel: Feel, seed: int, bars: int | None = None) -> DrumPattern:
    """Play a pattern with a feel, out to `bars` (its own length if not given).

    In order: loop and fill, set dynamics, roll hats, swing, then nudge timing. The same
    pattern, feel, seed and length always give the same result.
    """
    rng = random.Random(seed)
    played = extend(pattern, pattern.bars if bars is None else bars, rng, fills=feel.fills)
    played = dynamics(played, rng, levels=feel.levels, spread=feel.velocity_spread)
    played = rolls(played, rng, feel.rolls)
    played = swing(played, feel.swing, feel.swing_unit)
    return nudge(played, rng, feel.timing_spread)


def play_preset(
    preset: Preset,
    seed: int,
    bars: int | None = None,
    *,
    swing: int | None = None,
    rolls: float | None = None,
) -> DrumPattern:
    """A preset played with its style's feel, as `drums generate` plays it: out to `bars`,
    with `swing` and `rolls` in place of the style's if given.

    The same preset, seed, bars, swing and rolls always give the same pattern, so another
    part, such as a bass line, can be made to fit drums already written.
    """
    feel = STYLE_FEELS[preset.style]
    feel = replace(
        feel,
        swing=feel.swing if swing is None else swing,
        rolls=feel.rolls if rolls is None else rolls,
    )
    return apply_feel(preset.pattern, feel, seed, bars)
