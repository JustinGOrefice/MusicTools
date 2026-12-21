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
    WEST_COAST = "west-coast"
    CRUNK = "crunk"
    MEMPHIS = "memphis"
    BOUNCE = "bounce"
    ELECTRO = "electro"
    JERSEY_CLUB = "jersey-club"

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
    Style.WEST_COAST: (90, 100),
    Style.CRUNK: (72, 105),  # the slow 75-80 tapes up to the 100-105 club records
    Style.MEMPHIS: (120, 160),
    Style.BOUNCE: (95, 110),
    Style.ELECTRO: (100, 130),  # old-school 808 rap from about 100, electro to 130
    Style.JERSEY_CLUB: (130, 150),
}
_HALF_TIME = {Style.TRAP, Style.DRILL, Style.MEMPHIS}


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
    # West Coast, in its G-funk form: slow, in full time, lightly swung, with a clap on 2
    # and 4 and a fairly sparse kick, since the bass carries the rhythm. Open hats on the
    # kicks and claps, tambourine and shaker give it its shine.
    _preset(
        "west-coast-open-hat",
        Style.WEST_COAST,
        "Clap on 2 and 4, open hat on nearly every kick and clap, soft closed hats",
        """
        kick        x...|..x.|x...|....||x...|....|x.x.|..x.
        clap        ....|x...|....|x...||....|x...|....|x...
        hat         ..o.|....|..o.|..o.||..o.|..o.|....|..o.
        open-hat    x...|x.x.|x...|x...||x...|x...|x.x.|x...
        tambourine  ....|x...|....|x...||....|x...|....|x...
        """,
    ),
    _preset(
        "west-coast-shaker",
        Style.WEST_COAST,
        "Snare and clap stacked on 2 and 4, syncopated kick, 8th hats over a 16th shaker",
        """
        kick      x...|..x.|..x.|....||x..x|....|x...|..x.
        snare     ....|x...|....|x...||....|x...|....|x...
        clap      ....|x...|....|x...||....|x...|....|x...
        hat       x.x.|x.x.|x.x.|x.x.||x.x.|x.x.|x.x.|x...
        open-hat  ....|....|....|....||....|....|....|..x.
        shaker    xoxo|xoxo|xoxo|xoxo||xoxo|xoxo|xoxo|xoxo
        """,
    ),
    _preset(
        "west-coast-sparse-kick",
        Style.WEST_COAST,
        "Four bars of sparse kick, snare and clap on 2 and 4, a turnaround to end",
        """
        kick      x...|....|..x.|....||x...|....|x...|....||x...|....|..x.|....||x...|..x.|....|....
        snare     ....|x...|....|x...||....|x...|....|x...||....|x...|....|x...||....|x...|....|x.ox
        clap      ....|x...|....|x...||....|x...|....|x...||....|x...|....|x...||....|x...|....|x...
        hat       xoxo|xoxo|xoxo|xoxo||xoxo|xoxo|xoxo|xoxo||xoxo|xoxo|xoxo|xoxo||xoxo|xoxo|xoxo|xo..
        open-hat  ....|....|....|....||....|....|....|....||....|....|....|....||....|....|....|..x.
        """,
    ),
    # Crunk: a stripped-down drum machine loop in full time. 808 claps on 2 and 4 carry the
    # backbeat, alone or over a snare, with two or three booming kicks a bar and busy
    # straight hats.
    _preset(
        "crunk-sixteenth-hats",
        Style.CRUNK,
        "808 claps on 2 and 4, two or three booming kicks and steady flat 16th hats",
        """
        kick  x...|..x.|....|....||x...|..x.|.x..|....
        clap  ....|x...|....|x...||....|x...|....|x...
        hat   xxxx|xxxx|xxxx|xxxx||xxxx|xxxx|xxxx|xxxx
        """,
    ),
    _preset(
        "crunk-snare-roll",
        Style.CRUNK,
        "Snare stacked on the claps, 8th hats and a rising 16th snare roll in bar 4",
        """
        kick   x...|..x.|....|....||x...|..x.|..x.|....||x...|..x.|....|....||x...|..x.|....|....
        snare  ....|x...|....|x...||....|x...|....|x...||....|x...|....|x...||....|x...|oooo|xxxX
        clap   ....|x...|....|x...||....|x...|....|x...||....|x...|....|x...||....|x...|....|x...
        hat    x.x.|x.x.|x.x.|x.x.||x.x.|x.x.|x.x.|x.x.||x.x.|x.x.|x.x.|x.x.||x.x.|x.x.|x.x.|x.x.
        """,
    ),
    _preset(
        "crunk-pushed-kick",
        Style.CRUNK,
        "Claps on 2 and 4, kick on 1 and 3, then a 16th before 3 and on 4, 16th hat runs",
        """
        kick  x...|....|x...|....||x...|...x|....|x...
        clap  ....|x...|....|x...||....|x...|....|x...
        hat   x.x.|x.x.|x.x.|xxxx||x.x.|x.x.|x.x.|xxxx
        """,
    ),
    # Memphis, from the 1990s tapes to the American phonk that grew from them: counted in
    # half time like trap, with the snare on 3, a sparse 808 kick, fast hats and a short,
    # syncopated cowbell figure.
    _preset(
        "memphis-running-hats",
        Style.MEMPHIS,
        "Snare and clap on 3, sparse kick, unbroken 16th hats, a short cowbell figure",
        """
        kick     x...|....|....|..x.||....|x...|..x.|....
        snare    ....|....|x...|....||....|....|x...|....
        clap     ....|....|x...|....||....|....|x...|....
        hat      xxxx|xxxx|xxxx|xxxx||xxxx|xxxx|xxxx|xxxx
        cowbell  x..x|..x.|....|....||x..x|..x.|....|....
        """,
    ),
    _preset(
        "memphis-cowbell-riff",
        Style.MEMPHIS,
        "Clap on 3, a kick on 1 and one more a bar, 8th hats, a two-bar cowbell riff",
        """
        kick     x...|....|...x|....||x...|....|....|..x.
        clap     ....|....|x...|....||....|....|x...|....
        hat      x.x.|x.x.|x.x.|x.x.||x.x.|x.x.|x.x.|xxxx
        cowbell  x...|..x.|....|x...||..x.|....|x..x|....
        """,
    ),
    _preset(
        "memphis-snare-roll",
        Style.MEMPHIS,
        "Snare and rim on 3, cowbell on the a of 1 and 3, open hat, snare roll in bar 4",
        """
        kick      x...|....|..x.|....||...x|..x.|....|....||x...|....|..x.|....||x...|....|....|....
        snare     ....|....|x...|....||....|....|x...|....||....|....|x...|....||....|....|x.oo|ooxX
        rim       ....|....|x...|....||....|....|x...|....||....|....|x...|....||....|....|x...|....
        hat       x.x.|x.xx|x.x.|x.x.||x.x.|x.xx|x.x.|x...||x.x.|x.xx|x.x.|x.x.||x.x.|x.xx|x.x.|....
        open-hat  ....|....|....|....||....|....|....|..x.||....|....|....|....||....|....|....|....
        cowbell   ...x|....|...x|....||...x|....|...x|.x..||...x|....|...x|....||...x|....|...x|....
        """,
    ),
    # New Orleans bounce: fast and in full time, a busy, syncopated kick, the backbeat on
    # 2 and 4, handclaps on every 8th, a looping cowbell and snare rolls into the next
    # section.
    _preset(
        "bounce-eighth-claps",
        Style.BOUNCE,
        "Handclaps on every 8th, snare on 2 and 4, kicks driving on the 8th-note grid",
        """
        kick   x...|..x.|x...|..x.||x...|..x.|x.x.|x...
        snare  ....|x...|....|x...||....|x...|....|x...
        clap   x.x.|X.x.|x.x.|X.x.||x.x.|X.x.|x.x.|X.x.
        """,
    ),
    _preset(
        "bounce-cowbell-loop",
        Style.BOUNCE,
        "Stuttering kick under a looping cowbell, claps on 2 and 4, 8th hats",
        """
        kick     x..x|..x.|x..x|..x.||x..x|..x.|x.x.|x...
        clap     ....|x...|....|x...||....|x...|....|x...
        hat      x.x.|x.x.|x.x.|x.x.||x.x.|x.x.|x.x.|x.x.
        cowbell  ..x.|.x..|..x.|.x..||..x.|.x..|....|.x..
        """,
    ),
    _preset(
        "bounce-snare-roll",
        Style.BOUNCE,
        "Snare and clap on 2 and 4, off-beat snares, 16th hats, a snare roll ending bar 2",
        """
        kick   x.x.|...x|x...|.x..||x.x.|...x|x...|....
        snare  ....|X...|..x.|X..o||....|X...|..x.|xxxX
        clap   ....|x...|....|x...||....|x...|....|x...
        hat    xoxo|xoxo|xoxo|xoxo||xoxo|xoxo|xoxo|xoxo
        """,
    ),
    # Electro and old-school 808: machine-straight patterns in full time, with the kick on
    # 1 and syncopated around a backbeat on 2 and 4, at two levels only, normal and accent,
    # as an 808 plays them. Cowbell and toms for colour.
    _preset(
        "electro-syncopated-kick",
        Style.ELECTRO,
        "Kick on 1 and the ands of 2 and 3, snare on 2 and 4, gappy 16th hats",
        """
        kick      x...|..x.|..x.|....||x...|..x.|..x.|.x..
        snare     ....|x...|....|x...||....|x...|....|x...
        clap      ....|....|....|x...||....|....|....|x...
        hat       x.xx|x.xx|x.xx|x.xx||x.xx|x.xx|x.xx|x.x.
        open-hat  ....|....|....|....||....|....|....|...x
        """,
    ),
    _preset(
        "electro-cowbell",
        Style.ELECTRO,
        "Clap alone on 2 and 4, a sparse kick, 8th hats and a busy, syncopated cowbell",
        """
        kick     x...|..x.|....|....||x...|....|..x.|.x..
        clap     ....|x...|....|x...||....|x...|....|x...
        hat      x.x.|x.x.|x.x.|x.x.||x.x.|x.x.|x.x.|x.x.
        cowbell  x..x|..x.|x..x|..x.||x..x|..x.|x..x|..x.
        """,
    ),
    _preset(
        "electro-tom-fill",
        Style.ELECTRO,
        "Accented snare and clap on 2 and 4, steady 16th hats, a tom run in bar 4",
        """
        kick      x...|..x.|...x|....||x...|..x.|...x|.x..||x...|..x.|...x|....||x...|..x.|....|....
        snare     ....|X...|....|X...||....|X...|....|X...||....|X...|....|X...||....|X...|....|X...
        clap      ....|X...|....|X...||....|X...|....|X...||....|X...|....|X...||....|X...|....|X...
        rim       ....|....|....|....||....|....|..x.|..x.||....|....|....|....||....|....|....|....
        hat       xxxx|Xxxx|xxxx|Xxxx||xxxx|Xxxx|xxxx|Xxxx||xxxx|Xxxx|xxxx|Xxxx||xxxx|Xxxx|xxxx|Xxxx
        high-tom  ....|....|....|....||....|....|....|....||....|....|....|....||....|....|x.x.|....
        mid-tom   ....|....|....|....||....|....|....|....||....|....|....|....||....|....|...x|.x..
        low-tom   ....|....|....|....||....|....|....|....||....|....|....|....||....|....|....|..xx
        """,
    ),
    # Jersey club, and the hip hop that borrows it: in full time, every bar has five kicks,
    # on 1, 2, 3, the a of 3 and the and of 4, with sparse drums around them.
    _preset(
        "jersey-club-five-kick",
        Style.JERSEY_CLUB,
        "Five kicks on 1, 2, 3, the a of 3 and the and of 4; clap and hat on 2 and 4",
        """
        kick  x...|x...|x..x|..x.
        clap  ....|x...|....|x...
        hat   ....|x...|....|x...
        """,
    ),
    _preset(
        "jersey-club-squeak",
        Style.JERSEY_CLUB,
        "Snare doubling the kicks on 3 and the a of 3, a squeak on perc between the kicks",
        """
        kick   x...|x...|x..x|..x.||x...|x...|x..x|..x.
        snare  ....|....|x..x|....||....|....|x.ox|....
        hat    ....|x...|....|x...||....|x...|....|x...
        perc   ..x.|..x.|....|....||..xo|..x.|....|....
        """,
    ),
    _preset(
        "jersey-club-drill-hats",
        Style.JERSEY_CLUB,
        "Five kicks, clap on 2 and 4, skippy hats between the kicks, a ghost-kick pickup",
        """
        kick      x...|x...|x..x|..x.||x...|x...|x..x|.oxo
        clap      ....|x...|....|x...||....|x...|..o.|x...
        hat       ..xx|.xx.|.xx.|xx..||..xx|.xx.|....|x...
        open-hat  ....|....|....|....||....|....|..x.|....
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
