"""What the commands share: option types, seeds chosen for you, commands to type again, and
writing files safely."""

import argparse
import math
import os
import re
import secrets
import sys
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from pathlib import Path

from musictools.drums.presets import Preset, Style, get_preset
from musictools.midi import Clip, midi_bytes
from musictools.theory import Chord, Key, Numeral, parse_progression

LOWEST_BPM, HIGHEST_BPM = 20, 999
"""Ableton Live's tempo range."""
SEEDS = 10_000
"""Seeds chosen for you run from 0 to 9999, short enough to type back in."""
SEPARATORS = tuple(sep for sep in (os.sep, os.altsep) if sep)
"""What a folder given on the command line can end with, as in `beats/`."""
MIDI_SUFFIXES = (".mid", ".midi")
MAX_COUNT = 100
"""The most melodies or bass lines one command writes, as `--count` asks for."""

_PLAIN = re.compile(r"[\w./:-]+")  # text every shell reads as it is
_EXPANDED = re.compile(r'[$`!"]')  # what a shell can change or end early in double quotes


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


def _typed(value: str | float) -> str:
    """An option's value as it is typed on a command line.

    Text that needs quotes is in double ones, which cmd, PowerShell and POSIX shells all
    take. Text that those could change, such as a path with a `$`, is in single ones, which
    cmd does not take. Text with an apostrophe as well stays in double ones.

    A number is as short as it can be written and still read back as the same value: a rolls
    setting rounded even in its 7th digit can change the drums' timing.
    """
    if isinstance(value, str):
        if _PLAIN.fullmatch(value):
            return value
        quote = "'" if _EXPANDED.search(value) and "'" not in value else '"'
        return f"{quote}{value}{quote}"
    if isinstance(value, int):
        return str(value)
    short = f"{value:g}"
    return short if float(short) == value else repr(value)


def command_text(command: str, options: Mapping[str, str | float | None]) -> str:
    """A command to type, such as `musictools drums generate --preset lofi-rim --seed 7`,
    leaving out the options that are None. A value that starts with a dash is joined to its
    option with `=`, so that it is not read as an option itself."""
    given = [
        f"--{name}{'=' if str(value).startswith('-') else ' '}{_typed(value)}"
        for name, value in options.items()
        if value is not None
    ]
    return " ".join(["musictools", command, *given])


def named_midi(clip: Clip, name: str, tempo: float) -> bytes:
    """A clip as the MIDI file written for it, with its name and a tempo."""
    signature = clip.time_signature
    return midi_bytes(
        Clip(clip.notes, clip.length, name=name, tempo=tempo, time_signature=signature)
    )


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


@contextmanager
def _writing(path: Path) -> Iterator[None]:
    """Report a file that cannot be written as the command's error."""
    try:
        yield
    except OSError as error:
        raise CommandError(f"cannot write {path}: {error.strerror or error}") from None


def _old_contents(path: Path) -> bytes | None:
    """What a file holds, or None if it is not there. Opened for writing as well, so that
    one that is locked, read-only or a folder fails here, before anything is changed."""
    try:
        with path.open("r+b") as file:
            return file.read()
    except FileNotFoundError:
        return None


def _put_back(changed: Iterable[Path], old: Mapping[Path, bytes | None]) -> list[Path]:
    """Undo the changes to some files, and return any that could not be put back."""
    stuck = []
    for path in changed:
        contents = old[path]
        try:
            if contents is None:
                path.unlink()
            else:
                path.write_bytes(contents)
        except OSError:
            stuck.append(path)
    return stuck


def _replace_files(files: Sequence[tuple[Path, bytes]]) -> None:
    """Write every file over what is there, or if one cannot be written, leave them all as
    they were.

    They are written in place, rather than beside the old ones and swapped in: Windows
    refuses to swap a file that another program only has open to read, and a swap would
    lose a file's permissions and links.
    """
    old: dict[Path, bytes | None] = {}
    for path, _ in files:
        with _writing(path):
            old[path] = _old_contents(path)
    changed: list[Path] = []
    try:
        for path, data in files:
            with _writing(path), path.open("wb") as file:
                changed.append(path)
                file.write(data)
    except CommandError as failure:
        stuck = _put_back(changed, old)
        if stuck:
            names = ", ".join(map(str, stuck))
            raise CommandError(f"{failure}; could not put back {names}") from None
        raise
    except KeyboardInterrupt:
        _put_back(changed, old)
        raise


def write_files(files: Sequence[tuple[Path, bytes]], *, force: bool) -> None:
    """Write every file, or none if any is already there and `force` is off. With `force`,
    files already there are replaced, all of them or, if one cannot be, none. The folders
    they go in are made first if they are not there."""
    taken = [str(path) for path, _ in files if path.exists()]
    if taken and not force:
        exist = "already exists" if len(taken) == 1 else "already exist"
        them = "it" if len(taken) == 1 else "them"
        raise CommandError(f"{', '.join(taken)} {exist}; pass --force to replace {them}")
    _make_folders(path for path, _ in files)
    if force:
        _replace_files(files)
        return
    for path, data in files:
        with _writing(path), path.open("xb") as file:
            file.write(data)
