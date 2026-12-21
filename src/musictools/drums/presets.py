"""Named drum patterns: the grooves hip hop producers reach for, in step notation.

Presets are written straight and on the grid. Swing, velocity variation and hat rolls
come from the feel transforms, applied on top. Names describe the groove, never a song or
an artist.
"""

import re
from dataclasses import dataclass, field
from enum import StrEnum

from musictools.drums.notation import parse_pattern
from musictools.drums.pattern import DrumPattern


class Style(StrEnum):
    """A family of hip hop grooves. The value is the style's name on the command line."""

    BOOM_BAP = "boom-bap"
    TRAP = "trap"
    DRILL = "drill"
    LOFI = "lofi"

    @classmethod
    def named(cls, name: str) -> Style:
        """The style with this name, allowing spaces or no dash: "boom bap", "lo-fi"."""
        key = re.sub(r"[\s_-]+", "", name.lower())
        for style in cls:
            if style.value.replace("-", "") == key:
                return style
        choices = ", ".join(style.value for style in cls)
        raise ValueError(f"unknown style {name!r}; choose one of: {choices}")


_NAME = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")


@dataclass(frozen=True, slots=True)
class Preset:
    """A named pattern, with the style, tempo range and feel it is meant for.

    `half_time` says the groove is counted at half the tempo: a trap beat at 140 BPM has
    its backbeat on beat 3 and feels like 70.
    """

    name: str
    style: Style
    description: str
    tempo: tuple[int, int]
    half_time: bool
    notation: str
    steps_per_bar: int = 16
    pattern: DrumPattern = field(init=False, compare=False, repr=False)

    def __post_init__(self) -> None:
        if not _NAME.fullmatch(self.name):
            raise ValueError(f"preset name {self.name!r} must be lowercase words joined by -")
        low, high = self.tempo
        if not 0 < low <= high:
            raise ValueError(f"{self.name}: tempo range {self.tempo} must run low to high")
        try:
            pattern = parse_pattern(self.notation, self.steps_per_bar)
        except ValueError as error:
            raise ValueError(f"{self.name}: {error}") from None
        object.__setattr__(self, "pattern", pattern)

    @property
    def default_tempo(self) -> int:
        """The middle of the tempo range, rounded down."""
        return sum(self.tempo) // 2


_TEMPOS = {
    Style.BOOM_BAP: (85, 95),
    Style.TRAP: (130, 160),
    Style.DRILL: (140, 150),
    Style.LOFI: (70, 90),
}
_HALF_TIME = {Style.TRAP, Style.DRILL}


def _preset(name: str, style: Style, description: str, notation: str) -> Preset:
    rows = "\n".join(line.strip() for line in notation.strip().splitlines())
    return Preset(name, style, description, _TEMPOS[style], style in _HALF_TIME, rows)


PRESETS = (
    # Boom bap: kick on 1 and a syncopated second kick, snare on 2 and 4.
    _preset(
        "boom-bap-classic",
        Style.BOOM_BAP,
        "Kick on 1 and the and of 3, snare on 2 and 4, straight 8th hats",
        """
        kick   x...|....|..x.|....||x...|...x|..x.|....
        snare  ....|x...|....|x...||....|x...|....|x...
        hat    x.x.|x.x.|x.x.|x.x.||x.x.|x.x.|x.x.|x.x.
        """,
    ),
    _preset(
        "boom-bap-open-hat",
        Style.BOOM_BAP,
        "Double kick on 3 and an open hat on the and of 4 to lift into the next bar",
        """
        kick      x...|....|x.x.|....
        snare     ....|x...|....|x...
        hat       x.x.|x.x.|x.x.|x...
        open-hat  ....|....|....|..x.
        """,
    ),
    _preset(
        "boom-bap-ghost-snare",
        Style.BOOM_BAP,
        "Busy kick, ghost snares before the backbeat and soft-loud 16th hats",
        """
        kick   x...|..x.|..x.|....||x...|..x.|....|.x..
        snare  ....|x..o|....|x...||....|x..o|..o.|x...
        hat    xoxo|xoxo|xoxo|xoxo||xoxo|xoxo|xoxo|xoxo
        """,
    ),
    # Trap: counted in half time, so the backbeat lands on beat 3 of each bar.
    _preset(
        "trap-sparse-kick",
        Style.TRAP,
        "Clap on 3, a few syncopated kicks and 8th hats ready for rolls",
        """
        kick  x...|....|..x.|....||..x.|....|....|.x..
        clap  ....|....|x...|....||....|....|x...|....
        hat   x.x.|x.x.|x.x.|x.x.||x.x.|x.x.|x.x.|x.x.
        """,
    ),
    _preset(
        "trap-sixteenth-hats",
        Style.TRAP,
        "Snare on 3 under steady 16th hats with soft off-beats",
        """
        kick   x...|...x|....|..x.
        snare  ....|....|x...|....
        hat    xoxo|xoxo|xoxo|xoxo
        """,
    ),
    _preset(
        "trap-open-hat",
        Style.TRAP,
        "Snare and clap stacked on 3, bouncing kick, open hat closing the loop",
        """
        kick      x..x|....|..x.|....||x...|..x.|....|x...
        snare     ....|....|x...|....||....|....|x...|....
        clap      ....|....|x...|....||....|....|x...|....
        hat       x.x.|x.x.|x.x.|x.x.||x.x.|x.x.|x.x.|x...
        open-hat  ....|....|....|....||....|....|....|..x.
        """,
    ),
    # Drill, as played in Chicago and New York: the snare stays on 3 in every bar, as in
    # trap, under sparse, syncopated kicks and hats that leave gaps for rolls to fill. A
    # rim or clap only ever doubles the snare.
    _preset(
        "drill-ghost-snare",
        Style.DRILL,
        "Snare on 3 with a ghost on the and of 4, offbeat kicks and gaps in the hats",
        """
        kick   x...|..x.|....|.x..||x..x|....|..x.|....
        snare  ....|....|x...|..o.||....|....|x...|..o.
        hat    x.xx|x.x.|x...|x.x.||x.xx|x.x.|x...|x.xx
        """,
    ),
    _preset(
        "drill-open-hat",
        Style.DRILL,
        "Snare and clap on 3, an open hat on the and of 2 leading in, sparse kick",
        """
        kick      x...|....|...x|....||x...|.x..|....|..x.
        snare     ....|....|x...|....||....|....|x...|....
        clap      ....|....|x...|....||....|....|x...|....
        hat       x.x.|x...|x.x.|x...||x.x.|x...|x.x.|x.xx
        open-hat  ....|..x.|....|....||....|..x.|....|....
        """,
    ),
    _preset(
        "drill-rim-snare",
        Style.DRILL,
        "Accented snare doubled by a rim on 3, bouncing kick, bursts of 16th hats",
        """
        kick   x..x|..x.|....|....||x...|..xx|....|.x..
        snare  ....|....|X...|....||....|....|X...|....
        rim    ....|....|x...|....||....|....|x...|....
        hat    xxx.|xx.x|x...|xxx.||xxx.|xx.x|x...|x.x.
        """,
    ),
    # Lo-fi: relaxed boom bap with fewer hits and softer hats.
    _preset(
        "lofi-dusty",
        Style.LOFI,
        "Laid-back kick, snare on 2 and 4 and soft 8th hats",
        """
        kick   x...|....|.x..|....
        snare  ....|x...|....|x...
        hat    o.o.|o.o.|o.o.|o.o.
        """,
    ),
    _preset(
        "lofi-rim",
        Style.LOFI,
        "Rim click in place of a snare over a sparse kick and gentle hats",
        """
        kick  x...|....|..x.|....||x...|..x.|....|....
        rim   ....|x...|....|x...||....|x...|....|x..o
        hat   o...|o.o.|o...|o.o.||o...|o.o.|o...|o.o.
        """,
    ),
    _preset(
        "lofi-sleepy",
        Style.LOFI,
        "Two-bar loop with a late kick, soft hats and a quiet open hat",
        """
        kick      x...|....|....|..x.||....|x...|..x.|....
        snare     ....|x...|....|x...||....|x...|....|x...
        hat       o.o.|o.o.|o.o.|o...||o.o.|o.o.|o.o.|o...
        open-hat  ....|....|....|..o.||....|....|....|..o.
        """,
    ),
)
"""Every preset, grouped by style."""


def get_preset(name: str) -> Preset:
    """The preset with this name, such as "trap-sparse-kick"."""
    for preset in PRESETS:
        if preset.name == name.strip().lower():
            return preset
    choices = ", ".join(preset.name for preset in PRESETS)
    raise ValueError(f"unknown preset {name!r}; choose one of: {choices}")


def pick_preset(style: Style, seed: int) -> Preset:
    """The preset of `style` that `seed` picks, as `drums generate --style` does: the
    seed's place in the style's presets, counted round."""
    if not isinstance(style, Style):
        raise TypeError(f"style must be a Style, such as Style.TRAP, not {style!r}")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise TypeError(f"seed must be an int, not {seed!r}")
    choices = presets_for(style)
    return choices[seed % len(choices)]


def presets_for(style: Style | str | None = None) -> tuple[Preset, ...]:
    """The presets of one style, given as a Style or its name, or every preset."""
    if style is None:
        return PRESETS
    wanted = style if isinstance(style, Style) else Style.named(style)
    return tuple(preset for preset in PRESETS if preset.style is wanted)
