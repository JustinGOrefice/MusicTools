"""808 bass lines: notes on the kicks of a drum pattern, mostly on the root.

The bass starts a note only where the kick hits, so it locks to the drums, and takes each
kick's velocity. It sits on the key's tonic, or with chords on each bar's chord root,
and now and then moves to the fifth, the octave or a scale step leading to the next
root, most often at the end of a bar, and more so at the end of a 4-bar phrase. With
chords, no note rings on into a bar with another root. It plays one note at a time,
since most 808 instruments glide or cut off when notes overlap.
"""

import math
import random
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from fractions import Fraction

from musictools.drums.pattern import BEATS_PER_BAR, DrumPattern, Hit, Instrument
from musictools.drums.presets import Style
from musictools.melody.harmony import chords_by_bar, progression_in_key
from musictools.melody.settings import check_int, check_share
from musictools.midi import Clip, Note
from musictools.theory import Chord, Key, Numeral

_OCTAVE = 12
_FIFTH = 7
_OCTAVE_OFFSET = 2  # MIDI 0 is in octave -2, so octave n starts at (n + 2) * 12
_WIDEST_STEP = 3  # no scale leaves a gap wider than a minor third

LOWEST_OCTAVE, HIGHEST_OCTAVE = -1, 6
"""The octaves the roots can sit in, so that every note the bass can play is in MIDI."""
PHRASE_BARS = 4
"""Bars to a phrase, as the drums fill the last bar of every four. The line's last bar
ends a phrase too, as the loop comes round to its start there."""
SHORT = Fraction(1, 2)
"""The longest a note cut short lasts, in beats: an 8th."""
END_OF_BAR = 2
END_OF_PHRASE = 3
"""How many times likelier a move is on the last note of a bar, and of a phrase."""


class Move(StrEnum):
    """Where a note other than the root goes."""

    OCTAVE = "octave"  # the root an octave up
    FIFTH = "fifth"  # the fifth above the root
    STEP = "step"  # a scale step from the next note's root, leading into it


@dataclass(frozen=True, slots=True)
class BassSettings:
    """How a bass line is played.

    - `octave`: the octave the roots sit in, C to B, counted as in Ableton Live, where
      middle C is C3: from -1 to 6. In octave 0, the default, the roots are the 33 to 62
      Hz an 808 is usually tuned to, whatever the key. Moves reach an octave above it
      and a step below.
    - `density`: the share of kicks, after the first in each bar, that start a note,
      more than 0 and at most 1. The first kick in each bar always does.
    - `hold`: the chance that a note is held until the next starts, rather than cut
      short to at most an 8th. With chords, a held note stops at the next bar with
      another root, leaving that bar silent until its first note.
    - `moves`: the chance that a note, other than the first in its bar, leaves the root.
      It is `END_OF_BAR` times likelier on the last note of a bar, and `END_OF_PHRASE`
      times on the last note of a phrase (see `PHRASE_BARS`). A bar's first note never
      moves, so a phrase's last bar with a single note, as a drum fill can leave it,
      stays on the root.
    - `octaves`, `fifths` and `steps`: how a move is shared out between the root an
      octave up, the fifth above it, and a scale step leading into the next note's root.
      Each is a weight of 0 or more; they cannot all be 0.
    """

    octave: int = 0
    density: float = 0.85
    hold: float = 0.75
    moves: float = 0.15
    octaves: float = 1.0
    fifths: float = 1.0
    steps: float = 1.0

    def __post_init__(self) -> None:
        if check_int(self.octave, "octave") not in range(LOWEST_OCTAVE, HIGHEST_OCTAVE + 1):
            raise ValueError(
                f"octave must be from {LOWEST_OCTAVE} to {HIGHEST_OCTAVE}, not {self.octave}"
            )
        check_share(self.density, "density", zero=False)
        check_share(self.hold, "hold")
        check_share(self.moves, "moves")
        for name in ("octaves", "fifths", "steps"):
            weight = getattr(self, name)
            if isinstance(weight, bool) or not isinstance(weight, int | float):
                raise TypeError(f"{name} must be a number, not {weight!r}")
            if not math.isfinite(weight) or weight < 0:
                raise ValueError(f"{name} must be 0 or more, not {weight}")
        if not self.octaves + self.fifths + self.steps:
            raise ValueError("octaves, fifths and steps cannot all be 0")

    @property
    def weights(self) -> dict[Move, float]:
        return {Move.OCTAVE: self.octaves, Move.FIFTH: self.fifths, Move.STEP: self.steps}

    def pitch_range(self) -> tuple[int, int]:
        """The lowest and highest pitch the bass can play: a scale step below the
        octave the roots sit in, to an octave above it."""
        bottom = (self.octave + _OCTAVE_OFFSET) * _OCTAVE
        return bottom - _WIDEST_STEP, bottom + 2 * _OCTAVE - 1


BASS_STYLES = {
    Style.BOOM_BAP: BassSettings(density=0.8, hold=0.4, moves=0.2, fifths=2, steps=2),
    Style.TRAP: BassSettings(density=0.9, hold=0.8, moves=0.15, octaves=2),
    Style.DRILL: BassSettings(density=0.85, hold=0.9, moves=0.25, steps=2),
    Style.LOFI: BassSettings(density=0.7, hold=0.7, moves=0.2, fifths=2),
    Style.WEST_COAST: BassSettings(density=0.9, hold=0.7, moves=0.35, octaves=2, steps=2),
    Style.CRUNK: BassSettings(density=0.95, hold=0.7, moves=0.1, octaves=2, steps=0),
    Style.MEMPHIS: BassSettings(density=0.75, hold=0.85, moves=0.15, octaves=2),
    Style.BOUNCE: BassSettings(density=0.8, hold=0.35, moves=0.3, octaves=2, fifths=2),
    Style.ELECTRO: BassSettings(density=0.9, hold=0.3, moves=0.3, octaves=2),
    Style.JERSEY_CLUB: BassSettings(density=0.85, hold=0.35, moves=0.15, fifths=2),
}
"""How the bass plays over each style's drums: boom bap short and walking to the next
root, trap held with octave jumps, drill held longest, moving by steps, and lo-fi
sparser, falling to the fifth.

West Coast plays a funk line, held and moving most, by octaves and steps. Crunk plays
on nearly every kick and leaves the root rarely, to jump an octave or to the fifth, never
by step. Memphis holds a few
long notes, now and then an octave up. Bounce is short and punchy, moving to the fifth
and the octave. Electro is a staccato synth line jumping octaves. Jersey club plays short
notes on most of its five kicks, now and then to the fifth."""


@dataclass(frozen=True, slots=True)
class BassLine:
    """A generated bass line, with the key it is in and the chords it follows, if any."""

    clip: Clip
    key: Key
    chords: tuple[Chord, ...] = ()


def _root_class(chord: Chord, key: Key) -> int:
    """The pitch class the bass plays under a chord: its root, or if the key does not
    have it, its fifth, or else another of its notes the key has."""
    classes = chord.pitch_classes
    for pitch_class in (classes[0], classes[2], classes[1], *classes[3:]):
        if pitch_class in key.pitch_classes:
            return pitch_class
    raise ValueError(f"{chord} has none of the notes of {key} for the bass to play")


def _roots(key: Key, bars: int, settings: BassSettings, chords: Sequence[Chord]) -> list[int]:
    """Each bar's root, as a pitch in the octave the roots sit in: the tonic, or the root
    of each bar's chord."""
    bottom = (settings.octave + _OCTAVE_OFFSET) * _OCTAVE
    if not chords:
        return [bottom + key.pitch_classes[0]] * bars
    if len(chords) != bars:
        raise ValueError(f"a bass line of {bars} bars needs a chord for each, not {len(chords)}")
    return [bottom + _root_class(chord, key) for chord in chords]


def _kept(kicks: Sequence[Hit], rng: random.Random, density: float) -> list[Hit]:
    """The kicks that start a note: the first in each bar, and others by `density`."""
    kept = []
    bars_begun = set()
    for kick in kicks:
        bar = int(kick.position // BEATS_PER_BAR)
        if bar not in bars_begun or rng.random() < density:
            kept.append(kick)
        bars_begun.add(bar)
    return kept


def _step(key: Key, root: int, into: int, rng: random.Random) -> int:
    """A scale step from `into`, the next root, on the side the bass comes from, unless
    that is where it already is."""
    below = max(pitch for pitch in range(into - _WIDEST_STEP, into) if pitch in key)
    above = min(pitch for pitch in range(into + 1, into + _WIDEST_STEP + 1) if pitch in key)
    if root == into:
        sides = [below, above] if rng.random() < 1 / 2 else [above, below]
    else:
        sides = [below, above] if root < into else [above, below]
    return next(pitch for pitch in sides if pitch != root)


def _moved(key: Key, root: int, into: int, settings: BassSettings, rng: random.Random) -> int:
    """Where a move from `root` goes, by the settings' weights, among the moves the key
    allows: the fifth only if the key has it."""
    targets = {Move.OCTAVE: root + _OCTAVE, Move.STEP: _step(key, root, into, rng)}
    if root + _FIFTH in key:
        targets[Move.FIFTH] = root + _FIFTH
    moves = [move for move in targets if settings.weights[move]]
    if not moves:
        return root
    move = rng.choices(moves, [settings.weights[move] for move in moves])[0]
    return targets[move]


def _move_chance(settings: BassSettings, bar: int, bars: int, *, last_in_bar: bool) -> float:
    if not last_in_bar:
        return settings.moves
    phrase_ends = bar % PHRASE_BARS == PHRASE_BARS - 1 or bar == bars - 1
    return min(1, settings.moves * (END_OF_PHRASE if phrase_ends else END_OF_BAR))


def _room(start: Fraction, next_start: Fraction, bar: int, roots: Sequence[int]) -> Fraction:
    """How long a note from `start`, in `bar`, can last: until the next note starts, but
    not into a later bar with another root, where it would clash with that bar's chord."""
    for later in range(bar + 1, len(roots)):
        bar_line = Fraction(later * BEATS_PER_BAR)
        if bar_line >= next_start:
            break
        if roots[later] != roots[bar]:
            return bar_line - start
    return next_start - start


def bass_notes(
    rng: random.Random,
    key: Key,
    drums: DrumPattern,
    settings: BassSettings,
    chords: Sequence[Chord] = (),
) -> list[Note]:
    """A bass line's notes over the kicks of `drums`, drawing every random choice from
    `rng`. With `chords`, one for each bar, the bass follows their roots."""
    kicks = drums.hits(Instrument.KICK)
    if not kicks:
        raise ValueError("the drums have no kick for the bass to follow")
    roots = _roots(key, drums.bars, settings, chords)
    kept = _kept(kicks, rng, settings.density)
    bars = [int(kick.position // BEATS_PER_BAR) for kick in kept]
    notes = []
    for index, (kick, bar) in enumerate(zip(kept, bars, strict=True)):
        following = index + 1 < len(kept)
        next_start = kept[index + 1].position if following else drums.length
        next_bar = bars[index + 1] if following else bars[0]  # the loop comes round
        first_in_bar = index == 0 or bars[index - 1] != bar
        last_in_bar = next_bar != bar or not following
        pitch = roots[bar]
        chance = _move_chance(settings, bar, drums.bars, last_in_bar=last_in_bar)
        if not first_in_bar and rng.random() < chance:
            pitch = _moved(key, pitch, roots[next_bar], settings, rng)
        room = _room(kick.position, next_start, bar, roots)
        length = room if rng.random() < settings.hold else min(room / 2, SHORT)
        notes.append(Note(pitch, kick.position, length, kick.velocity))
    return notes


def generate_bass(  # noqa: PLR0913  (each is a separate option, all but three keywords)
    drums: DrumPattern,
    key: Key,
    seed: int,
    *,
    take: int = 1,
    settings: BassSettings | None = None,
    chords: str | Sequence[Chord | Numeral] | None = None,
) -> BassLine:
    """An 808 bass line in `key` over the kicks of `drums`, as a clip in 4/4 as long as
    they are.

    The seed and take decide every random choice, so the same drums, key, seed, take,
    settings and chords always give the same line. Pass the seed the drums were played
    with, and a take for each different line over them, from 1.

    `chords` is a progression for the bass to follow, a chord a bar, such as
    "i VI III VII" or "F#m D A E": it plays each chord's root, or if the key does not
    have it, the chord's fifth (see `musictools.melody.harmony`).
    """
    if not isinstance(drums, DrumPattern):
        raise TypeError(f"drums must be a DrumPattern, not {drums!r}")
    if not isinstance(key, Key):
        raise TypeError(f"key must be a Key, such as Key.parse('F# minor'), not {key!r}")
    check_int(seed, "seed")
    if check_int(take, "take") < 1:
        raise ValueError(f"take must be 1 or more, not {take}")
    if settings is None:
        settings = BassSettings()
    elif not isinstance(settings, BassSettings):
        raise TypeError(f"settings must be BassSettings or None, not {settings!r}")
    progression = () if chords is None else progression_in_key(chords, key)
    by_bar = chords_by_bar(progression, drums.bars) if progression else ()
    rng = random.Random(f"{seed} take {take}")  # a str seeds the same everywhere
    notes = bass_notes(rng, key, drums, settings, by_bar)
    clip = Clip(notes, drums.length, time_signature=(BEATS_PER_BAR, 4))
    return BassLine(clip, key, progression)
