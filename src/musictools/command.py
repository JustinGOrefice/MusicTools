"""What the commands share: option types, seeds chosen for you, and writing files safely."""

import argparse
import math
import os
import secrets
import sys
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path

from musictools.drums.presets import Preset, Style, get_preset
from musictools.theory import Chord, Key, Numeral, parse_progression

LOWEST_BPM, HIGHEST_BPM = 20, 999
"""Ableton Live's tempo range."""
SEEDS = 10_000
"""Seeds chosen for you run from 0 to 9999, short enough to type back in."""
SEPARATORS = tuple(sep for sep in (os.sep, os.altsep) if sep)
"""What a folder given on the command line can end with, as in `beats/`."""
MIDI_SUFFIXES = (".mid", ".midi")
LOWEST_OCTAVE, HIGHEST_OCTAVE = -2, 7
"""The octaves a melody can start in, numbered as in Ableton Live, where middle C is C3. From
octave 8, every style's range goes past the top of the MIDI range."""
STYLE_NAMES = ", ".join(style.value for style in Style)


class CommandError(Exception):
    """A problem to report on the command line, as a sentence, rather than a traceback."""


def report(failure: CommandError) -> int:
    """Print the problem as the command's error, and return the exit status for it."""
    print(f"musictools: error: {failure}", file=sys.stderr)
    return 1


def bars_text(count: int) -> str:
    return f"{count} bar" if count == 1 else f"{count} bars"


def whole_number(low: int, high: int | None = None) -> Callable[[str], int]:
    """An option type for a whole number from `low` to `high`, or with no `high`, any above."""

    def parse(text: str) -> int:
        try:
            value = int(text)
        except ValueError:
            raise argparse.ArgumentTypeError(f"{text!r} is not a whole number") from None
        if value < low or (high is not None and value > high):
            limit = f"from {low} to {high}" if high is not None else f"{low} or more"
            raise argparse.ArgumentTypeError(f"must be {limit}, not {value}")
        return value

    return parse


def number(low: float, high: float) -> Callable[[str], float]:
    """An option type for a number from `low` to `high`."""

    def parse(text: str) -> float:
        try:
            value = float(text)
        except ValueError:
            raise argparse.ArgumentTypeError(f"{text!r} is not a number") from None
        if not (math.isfinite(value) and low <= value <= high):
            raise argparse.ArgumentTypeError(f"must be from {low:g} to {high:g}, not {text}")
        return value

    return parse


def style_named(text: str) -> Style:
    """An option type for a style, as `Style.named` reads it."""
    try:
        return Style.named(text)
    except ValueError as error:
        raise argparse.ArgumentTypeError(str(error)) from None


def preset_named(text: str) -> Preset:
    """An option type for a drum preset, by name."""
    try:
        return get_preset(text)
    except ValueError as error:
        raise argparse.ArgumentTypeError(str(error)) from None


def progression(text: str) -> tuple[Chord | Numeral, ...]:
    """An option type for a chord progression, as numerals or chord names. Which chords
    numerals name waits for the key."""
    try:
        return parse_progression(text)
    except ValueError as error:
        raise argparse.ArgumentTypeError(str(error)) from None


def key_name(key: Key) -> str:
    """A key as it goes in a file name, such as F#-harmonic-minor."""
    return "-".join([key.tonic, *key.scale.name.split()])


def names_folder(out: str) -> bool:
    """Whether `--out` names a folder rather than a file: it does unless it ends in .mid,
    and always if it ends in a separator, like `beats/`, or is a folder already."""
    path = Path(out)  # Path drops a trailing separator, so check the text for one first
    return out.endswith(SEPARATORS) or path.is_dir() or path.suffix.lower() not in MIDI_SUFFIXES


def file_targets(out: str | None, names: Sequence[str]) -> list[Path]:
    """Where each file goes, given the names that make each again.

    `--out` names a file if it ends in .mid, numbered -1, -2 and so on when there are
    several. Otherwise it names a folder, and each file goes in it under its name.
    """
    if out is None:
        return [Path(f"{name}.mid") for name in names]
    path = Path(out)
    if names_folder(out):
        return [path / f"{name}.mid" for name in names]
    if len(names) == 1:
        return [path]
    return [path.with_stem(f"{path.stem}-{number}") for number in range(1, len(names) + 1)]


def choose_seed(seed: int | None) -> int:
    """The seed given, or a new short one."""
    return secrets.randbelow(SEEDS) if seed is None else seed


def _make_folders(paths: Iterable[Path]) -> None:
    for folder in dict.fromkeys(path.parent for path in paths):
        try:
            folder.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            raise CommandError(f"cannot make folder {folder}: {error.strerror or error}") from None


def write_files(files: Sequence[tuple[Path, bytes]], *, force: bool) -> None:
    """Write every file, or none if any is already there and `force` is off. The folders
    they go in are made first if they are not there."""
    taken = [str(path) for path, _ in files if path.exists()]
    if taken and not force:
        exist = "already exists" if len(taken) == 1 else "already exist"
        them = "it" if len(taken) == 1 else "them"
        raise CommandError(f"{', '.join(taken)} {exist}; pass --force to replace {them}")
    _make_folders(path for path, _ in files)
    for path, data in files:
        try:
            with path.open("wb" if force else "xb") as file:
                file.write(data)
        except OSError as error:
            raise CommandError(f"cannot write {path}: {error.strerror or error}") from None
