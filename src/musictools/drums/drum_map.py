"""Drum maps: which MIDI note plays each instrument on a drum kit."""

import tomllib
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from os import PathLike
from pathlib import Path

from musictools.drums.pattern import Instrument
from musictools.theory import HIGHEST_PITCH, LOWEST_PITCH, parse_pitch


def _note(value: object, instrument: Instrument) -> int:
    if isinstance(value, str):
        try:
            return parse_pitch(value)
        except ValueError as error:
            raise ValueError(f"{instrument}: {error}") from None
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(
            f"{instrument}: a note must be a MIDI number or a name like C1, not {value!r}"
        )
    if not LOWEST_PITCH <= value <= HIGHEST_PITCH:
        raise ValueError(f"{instrument}: note must be from 0 to 127, not {value}")
    return value


@dataclass(frozen=True, slots=True, init=False)
class DrumMap:
    """The MIDI note for each instrument a kit has. Notes are numbers, or names like C1."""

    notes: tuple[tuple[Instrument, int], ...]

    def __init__(self, notes: Mapping[Instrument, int | str]) -> None:
        checked = []
        for instrument, note in notes.items():
            if not isinstance(instrument, Instrument):
                raise TypeError(f"a drum map must be keyed by Instrument, not {instrument!r}")
            checked.append((instrument, _note(note, instrument)))
        object.__setattr__(self, "notes", tuple(checked))

    def __getitem__(self, instrument: Instrument) -> int:
        return dict(self.notes)[instrument]

    def __contains__(self, instrument: object) -> bool:
        return instrument in dict(self.notes)

    def missing(self, instruments: Iterable[Instrument]) -> list[Instrument]:
        """The instruments, of those given, that this map has no note for."""
        return [instrument for instrument in instruments if instrument not in self]


GENERAL_MIDI = DrumMap(
    {
        Instrument.KICK: 36,  # C1, where Ableton's Drum Rack pads start
        Instrument.RIM: 37,  # side stick
        Instrument.SNARE: 38,
        Instrument.CLAP: 39,
        Instrument.PERC: 40,  # GM's second snare: a pad in a 16-pad kit, often a perc sound
        Instrument.CLOSED_HAT: 42,
        Instrument.LOW_TOM: 45,
        Instrument.OPEN_HAT: 46,
        Instrument.MID_TOM: 48,
        Instrument.CRASH: 49,
        Instrument.HIGH_TOM: 50,
        Instrument.TAMBOURINE: 54,  # past the 16 pads of a stock kit, as are the next two
        Instrument.COWBELL: 56,
        Instrument.SHAKER: 70,  # maracas
    }
)
"""The General MIDI drum notes, which most stock kits follow.

The first eleven fit the 16 pads a Drum Rack shows, C1 (36) to D#2 (51). Tambourine,
cowbell and shaker are at their own General MIDI notes, past those pads."""

PADS = range(36, 52)
"""The notes of the 16 pads a Drum Rack shows at first, C1 to D#2."""


def load_drum_map(path: str | PathLike[str]) -> DrumMap:
    """Read a drum map from a TOML file of `instrument = note` lines.

        kick = 36
        snare = "D1"
        hat = "F#1"

    The map holds only the instruments the file names; there is no fallback to General
    MIDI, so a pattern that uses an instrument the file leaves out is refused.
    """
    source = Path(path)
    try:
        # Windows PowerShell 5.1 and older Notepads start a UTF-8 file with a byte order
        # mark, which "utf-8-sig" skips and tomllib refuses.
        table = tomllib.loads(source.read_bytes().decode("utf-8-sig"))
    except tomllib.TOMLDecodeError as error:
        raise ValueError(f"{source}: not valid TOML: {error}") from None
    except UnicodeDecodeError:
        raise ValueError(f"{source}: not UTF-8 text, which TOML has to be") from None
    notes: dict[Instrument, int | str] = {}
    for name, value in table.items():
        try:
            instrument = Instrument.named(name)
            if instrument in notes:
                raise ValueError(f"{instrument} is mapped twice ({name!r} repeats it)")
            notes[instrument] = _note(value, instrument)
        except (TypeError, ValueError) as error:
            raise type(error)(f"{source}: {error}") from None
    return DrumMap(notes)
