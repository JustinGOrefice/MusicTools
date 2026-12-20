"""Step notation: drum patterns written one row per instrument, one character per step.

    kick   x...|....|..x.|....
    snare  ....|x...|....|x...
    hat    x.x.|x.x.|x.x.|x.x.

`x` is a hit, `X` an accent, `o` a ghost note and `.` a rest. `|` and spaces are only
there to read by, and are ignored; the formatter puts `|` between beats and `||` between
bars. The number of steps in a bar sets the grid: 16 for 16th notes, 12 or 24 for
triplets, 32 for 32nd notes. Blank lines and lines starting with `#` are skipped.
"""

from fractions import Fraction

from musictools.drums.pattern import (
    ACCENT,
    BEATS_PER_BAR,
    GHOST,
    NORMAL,
    DrumPattern,
    Hit,
    Instrument,
)

GRIDS = (16, 12, 24, 32, 48)
"""The grids the formatter tries, in order, when it is not given one."""

REST = "."
_SYMBOLS = {"x": NORMAL, "X": ACCENT, "o": GHOST}
_ACCENT_FROM = 115  # velocities this loud or louder print as X
_GHOST_UP_TO = 75  # velocities this soft or softer print as o
_BEAT = "|"
_BAR = "||"
_LIST_AT_MOST = 5  # off-grid hits named in an error before "and n more"


def _check_grid(steps_per_bar: int) -> int:
    if isinstance(steps_per_bar, bool) or not isinstance(steps_per_bar, int):
        raise TypeError(f"steps_per_bar must be an int, not {steps_per_bar!r}")
    if steps_per_bar <= 0 or steps_per_bar % BEATS_PER_BAR:
        raise ValueError(f"steps_per_bar must be a positive multiple of 4, not {steps_per_bar}")
    return steps_per_bar


def _parse_row(label: str, steps: str, steps_per_bar: int) -> tuple[Instrument, list[Hit]]:
    try:
        instrument = Instrument.named(label)
    except ValueError as error:
        raise ValueError(f"row {label!r}: {error}") from None
    hits = []
    for step, symbol in enumerate(steps):
        if symbol == REST:
            continue
        if symbol not in _SYMBOLS:
            raise ValueError(
                f"row {label!r}: unknown step {symbol!r} at step {step + 1}; "
                "use x (hit), X (accent), o (ghost) or . (rest)"
            )
        position = Fraction(step * BEATS_PER_BAR, steps_per_bar)
        hits.append(Hit(position, _SYMBOLS[symbol]))
    return instrument, hits


def parse_pattern(text: str, steps_per_bar: int = 16) -> DrumPattern:
    """Read a pattern written in step notation, with `steps_per_bar` steps to the bar."""
    _check_grid(steps_per_bar)
    tracks: dict[Instrument, list[Hit]] = {}
    first: tuple[str, int] | None = None  # the first row's label and step count
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        label, *rest = line.split(maxsplit=1)
        steps = "".join("".join(rest).split()).replace(_BEAT, "")
        if not steps:
            raise ValueError(f"row {label!r} has no steps")
        instrument, hits = _parse_row(label, steps, steps_per_bar)
        if instrument in tracks:
            raise ValueError(f"row {label!r}: {instrument} has a row already")
        if first is None:
            first = (label, len(steps))
        elif len(steps) != first[1]:
            raise ValueError(
                f"row {label!r} has {len(steps)} steps, but row {first[0]!r} has {first[1]}"
            )
        tracks[instrument] = hits
    if first is None:
        raise ValueError("no rows: write one line per instrument, such as 'kick x...x...'")
    if first[1] % steps_per_bar:
        raise ValueError(
            f"row {first[0]!r} has {first[1]} steps, which is not a whole number of "
            f"{steps_per_bar}-step bars"
        )
    return DrumPattern(first[1] // steps_per_bar, tracks)


def _step(position: Fraction, steps_per_bar: int) -> Fraction:
    return position * steps_per_bar / BEATS_PER_BAR


def _off_grid(pattern: DrumPattern, steps_per_bar: int) -> list[str]:
    return [
        f"{instrument} at beat {hit.position}"
        for instrument, hits in pattern.tracks
        for hit in hits
        if _step(hit.position, steps_per_bar).denominator != 1
    ]


def _symbol(velocity: int) -> str:
    if velocity >= _ACCENT_FROM:
        return "X"
    if velocity <= _GHOST_UP_TO:
        return "o"
    return "x"


def _row(cells: list[str], bars: int, steps_per_bar: int) -> str:
    per_beat = steps_per_bar // BEATS_PER_BAR
    beats = ["".join(cells[start : start + per_beat]) for start in range(0, len(cells), per_beat)]
    return _BAR.join(
        _BEAT.join(beats[bar * BEATS_PER_BAR : (bar + 1) * BEATS_PER_BAR]) for bar in range(bars)
    )


def format_pattern(pattern: DrumPattern, steps_per_bar: int | None = None) -> str:
    """Write a pattern in step notation, on the given grid or the first of `GRIDS` it fits.

    Velocities print as the nearest symbol: X from 115, o up to 75, x between. Hits that
    fall between the steps of the grid, as swing or a fine roll can leave them, are
    refused with a ValueError that lists them, since no row of steps can show them.
    """
    grids = GRIDS if steps_per_bar is None else (_check_grid(steps_per_bar),)
    grid = next((g for g in grids if not _off_grid(pattern, g)), None)
    if grid is None:
        off = _off_grid(pattern, grids[-1])
        shown = ", ".join(off[:_LIST_AT_MOST])
        if len(off) > _LIST_AT_MOST:
            shown += f" and {len(off) - _LIST_AT_MOST} more"
        raise ValueError(f"hits off a {grids[-1]}-step grid can't be written as steps: {shown}")
    width = max((len(instrument.value) for instrument in pattern.instruments), default=0) + 2
    lines = []
    for instrument, hits in pattern.tracks:
        cells = [REST] * (pattern.bars * grid)
        for hit in hits:
            cells[int(_step(hit.position, grid))] = _symbol(hit.velocity)
        lines.append(instrument.value.ljust(width) + _row(cells, pattern.bars, grid))
    return "\n".join(lines)
