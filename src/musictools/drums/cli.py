"""The `musictools drums` command: list the presets, show one, or generate a MIDI file."""

import argparse
import math
import os
import secrets
import sys
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from musictools.drums.clip import to_clip
from musictools.drums.drum_map import GENERAL_MIDI, DrumMap, load_drum_map
from musictools.drums.feel import STYLE_FEELS, apply_feel
from musictools.drums.pattern import DrumPattern, Instrument
from musictools.drums.presets import Preset, Style, get_preset, presets_for
from musictools.feel import MAX_SWING, STRAIGHT
from musictools.midi import midi_bytes

DEFAULT_BARS = 4
"""A 4-bar phrase, so the last bar gets a fill."""
MAX_BARS = 256
LOWEST_BPM, HIGHEST_BPM = 20, 999
"""Ableton Live's tempo range."""
SEEDS = 10_000
"""Seeds chosen for you run from 0 to 9999, short enough to type back in."""

_HATS = "hats"  # closed and open hats share a file when split, so the closed hat still chokes
_NOTATION_KEY = "x hit, X accent, o ghost, . rest; | between beats, || between bars"
_STYLE_NAMES = ", ".join(style.value for style in Style)


class _CommandError(Exception):
    """A problem to report on the command line, as a sentence, rather than a traceback."""


def _bars(count: int) -> str:
    return f"{count} bar" if count == 1 else f"{count} bars"


def _whole_number(low: int, high: int | None = None) -> Callable[[str], int]:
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


def _number(low: float, high: float) -> Callable[[str], float]:
    def parse(text: str) -> float:
        try:
            value = float(text)
        except ValueError:
            raise argparse.ArgumentTypeError(f"{text!r} is not a number") from None
        if not (math.isfinite(value) and low <= value <= high):
            raise argparse.ArgumentTypeError(f"must be from {low:g} to {high:g}, not {text}")
        return value

    return parse


def _style(text: str) -> Style:
    try:
        return Style.named(text)
    except ValueError as error:
        raise argparse.ArgumentTypeError(str(error)) from None


def _preset(text: str) -> Preset:
    try:
        return get_preset(text)
    except ValueError as error:
        raise argparse.ArgumentTypeError(str(error)) from None


def _tempo_range(preset: Preset) -> str:
    low, high = preset.tempo
    return f"{low}-{high}"


def _list(args: argparse.Namespace) -> int:
    rows = [("NAME", "STYLE", "BPM", "DESCRIPTION")]
    rows += [(p.name, p.style, _tempo_range(p), p.description) for p in presets_for(args.style)]
    widths = [max(len(row[column]) for row in rows) for column in range(3)]
    for *columns, description in rows:
        padded = [cell.ljust(width) for cell, width in zip(columns, widths, strict=True)]
        print("  ".join([*padded, description]))
    return 0


def _show(args: argparse.Namespace) -> int:
    preset: Preset = args.preset
    counted = " counted in half time" if preset.half_time else ""
    print(f"{preset.name}: {preset.style}, {_tempo_range(preset)} BPM{counted}, ", end="")
    print(_bars(preset.pattern.bars))
    print(preset.description)
    print()
    print(preset.notation)
    return 0


_SEPARATORS = tuple(sep for sep in (os.sep, os.altsep) if sep)


def _target(out: str | None, preset: Preset, seed: int) -> Path:
    """Where the file goes: `--out` as given, or PRESET-SEED.mid here or in `--out`'s folder.

    `--out` names a folder if one is there, or if it ends in a separator, like `beats/`.
    """
    named = f"{preset.name}-{seed}.mid"
    if out is None:
        return Path(named)
    path = Path(out)  # Path drops a trailing separator, so check the text for one first
    if path.is_dir():
        return path / named
    if out.endswith(_SEPARATORS):
        raise _CommandError(f"cannot write to {out}: no such folder")
    return path


def _split(pattern: DrumPattern) -> dict[str, list[Instrument]]:
    """The instruments each split file holds, named for the file: one each, hats together."""
    parts: dict[str, list[Instrument]] = {}
    for instrument, hits in pattern.tracks:
        if hits:
            hat = instrument in {Instrument.CLOSED_HAT, Instrument.OPEN_HAT}
            parts.setdefault(_HATS if hat else instrument.value, []).append(instrument)
    return parts


def _parts(
    pattern: DrumPattern, target: Path, name: str, *, split: bool
) -> list[tuple[Path, DrumPattern, str]]:
    """Each file's path, pattern and clip name: the whole pattern, or with `split` a part each."""
    if not split:
        return [(target, pattern, name)]
    return [
        (
            target.with_name(f"{target.stem}-{part}{target.suffix}"),
            DrumPattern(pattern.bars, {i: pattern.hits(i) for i in instruments}),
            f"{name} {part}",
        )
        for part, instruments in _split(pattern).items()
    ]


def _midi(pattern: DrumPattern, drum_map: DrumMap, name: str, tempo: float) -> bytes:
    try:
        return midi_bytes(to_clip(pattern, drum_map, name=name, tempo=tempo))
    except ValueError as error:  # the drum map has no note for an instrument played
        raise _CommandError(str(error)) from None


def _write(files: list[tuple[Path, bytes]], *, force: bool) -> None:
    """Write every file, or none if any is already there and `force` is off."""
    taken = [str(path) for path, _ in files if path.exists()]
    if taken and not force:
        exist = "already exists" if len(taken) == 1 else "already exist"
        them = "it" if len(taken) == 1 else "them"
        raise _CommandError(f"{', '.join(taken)} {exist}; pass --force to replace {them}")
    for path, data in files:
        try:
            with path.open("wb" if force else "xb") as file:
                file.write(data)
        except OSError as error:
            raise _CommandError(f"cannot write {path}: {error.strerror or error}") from None


def _drum_map(path: Path | None) -> DrumMap:
    if path is None:
        return GENERAL_MIDI
    try:
        return load_drum_map(path)
    except OSError as error:
        raise _CommandError(f"cannot read drum map {path}: {error.strerror or error}") from None
    except (TypeError, ValueError) as error:
        raise _CommandError(f"bad drum map {error}") from None


def _generate(args: argparse.Namespace) -> int:
    seed: int = secrets.randbelow(SEEDS) if args.seed is None else args.seed
    if args.preset is None:
        choices = presets_for(args.style)
        preset: Preset = choices[seed % len(choices)]
    else:
        preset = args.preset
    feel = STYLE_FEELS[preset.style]
    feel = replace(
        feel,
        swing=feel.swing if args.swing is None else args.swing,
        rolls=feel.rolls if args.rolls is None else args.rolls,
    )
    tempo: float = preset.default_tempo if args.bpm is None else args.bpm
    try:
        drum_map = _drum_map(args.drum_map)
        pattern = apply_feel(preset.pattern, feel, seed, args.bars)
        target = _target(args.out, preset, seed)
        made = f"{preset.name}-{seed}"  # the clip's name says how to make it again
        files = [
            (path, _midi(part, drum_map, clip_name, tempo))
            for path, part, clip_name in _parts(pattern, target, made, split=args.split)
        ]
        _write(files, force=args.force)
    except _CommandError as failure:
        print(f"musictools: error: {failure}", file=sys.stderr)
        return 1
    for path, _ in files:
        print(f"Wrote {path}")
    summary = f"{preset.name}: {_bars(args.bars)} at {tempo:g} BPM, seed {seed}"
    if args.seed is None:
        summary += f" (pass --seed {seed} with the same options to make it again)"
    print(summary)
    return 0


def _add_list(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    parser = commands.add_parser(
        "list", help="list the presets", description="List the drum presets."
    )
    parser.add_argument("--style", type=_style, help=f"only this style: {_STYLE_NAMES}")
    parser.set_defaults(run=_list)


def _add_show(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    parser = commands.add_parser(
        "show",
        help="print a preset in step notation",
        description="Print a preset's step notation as written, before swing or rolls.",
        epilog=f"Step notation: {_NOTATION_KEY}.",
    )
    parser.add_argument("preset", type=_preset, help="a preset name from `musictools drums list`")
    parser.set_defaults(run=_show)


def _add_generate(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    parser = commands.add_parser(
        "generate",
        help="write a pattern to a MIDI file",
        description=(
            "Play a preset with its style's feel and write it to a MIDI file, ready to drag "
            "onto a Drum Rack in Ableton Live."
        ),
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument(
        "--style",
        type=_style,
        help=f"{_STYLE_NAMES}; the seed picks one of the style's presets",
    )
    source.add_argument("--preset", type=_preset, help="a preset from `musictools drums list`")
    parser.add_argument(
        "--bars",
        type=_whole_number(1, MAX_BARS),
        default=DEFAULT_BARS,
        help=f"length in bars; every 4th bar gets a fill (default {DEFAULT_BARS})",
    )
    parser.add_argument(
        "--bpm",
        type=_number(LOWEST_BPM, HIGHEST_BPM),
        help="tempo stored in the file (default: the middle of the preset's range)",
    )
    parser.add_argument(
        "--swing",
        type=_whole_number(STRAIGHT, MAX_SWING),
        help=f"swing on 16ths, {STRAIGHT} (straight) to {MAX_SWING} (default: the style's)",
    )
    parser.add_argument(
        "--rolls",
        type=_number(0, 1),
        help="share of closed hats turned into rolls, 0 to 1 (default: the style's)",
    )
    parser.add_argument(
        "--seed",
        type=_whole_number(0),
        help="the same seed and options make the same file (default: a new one, printed)",
    )
    parser.add_argument(
        "--drum-map",
        type=Path,
        metavar="TOML",
        help="a file of `instrument = note` lines for your kit (default: General MIDI)",
    )
    parser.add_argument(
        "--out",
        help="file or folder to write to (default: PRESET-SEED.mid in this folder)",
    )
    parser.add_argument(
        "--split",
        action="store_true",
        help="write a file per instrument, closed and open hats together",
    )
    parser.add_argument("--force", action="store_true", help="replace files already there")
    parser.set_defaults(run=_generate)


def add_parser(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Add `drums` and its subcommands to the top-level command."""
    parser = commands.add_parser(
        "drums",
        help="hip hop drum patterns",
        description="Hip hop drum patterns: list the presets, show one, or generate a MIDI file.",
    )
    subcommands = parser.add_subparsers(metavar="COMMAND", required=True)
    _add_list(subcommands)
    _add_show(subcommands)
    _add_generate(subcommands)
