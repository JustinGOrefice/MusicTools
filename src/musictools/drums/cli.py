"""The `musictools drums` command: list the presets, show one, or generate a MIDI file."""

import argparse
from pathlib import Path

from musictools.command import (
    HIGHEST_BPM,
    LOWEST_BPM,
    CommandError,
    bars_text,
    choose_seed,
    names_folder,
    number,
    preset_named,
    report,
    style_named,
    whole_number,
    write_files,
)
from musictools.drums.clip import to_clip
from musictools.drums.drum_map import GENERAL_MIDI, PADS, DrumMap, load_drum_map
from musictools.drums.feel import play_preset
from musictools.drums.pattern import DrumPattern, Instrument
from musictools.drums.presets import STYLE_NAMES, Preset, pick_preset, presets_for
from musictools.feel import MAX_SWING, STRAIGHT
from musictools.midi import midi_bytes
from musictools.theory import pitch_name

DEFAULT_BARS = 4
"""A 4-bar phrase, so the last bar gets a fill in every style but Jersey club."""
MAX_BARS = 256

_HATS = "hats"  # closed and open hats share a file when split, so the closed hat still chokes
_NOTATION_KEY = "x hit, X accent, o ghost, . rest; | between beats, || between bars"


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
    print(bars_text(preset.pattern.bars))
    print(preset.description)
    print()
    print(preset.notation)
    return 0


def drums_name(preset: Preset, seed: int) -> str:
    """What to call a pattern: its preset and seed, which make it again."""
    return f"{preset.name}-{seed}"


def _target(out: str | None, preset: Preset, seed: int) -> Path:
    """Where the file goes: `--out` if it names a .mid file, or else PRESET-SEED.mid in the
    folder `--out` names, or here without `--out`."""
    named = Path(f"{drums_name(preset, seed)}.mid")
    if out is None:
        return named
    return Path(out) / named if names_folder(out) else Path(out)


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


def drums_midi(pattern: DrumPattern, drum_map: DrumMap, name: str, tempo: float) -> bytes:
    """A pattern as the MIDI file written for it, on the notes of a drum map."""
    try:
        return midi_bytes(to_clip(pattern, drum_map, name=name, tempo=tempo))
    except ValueError as error:  # the drum map has no note for an instrument played
        raise CommandError(str(error)) from None


def chosen_drum_map(path: Path | None) -> DrumMap:
    """The drum map `--drum-map` names, or General MIDI without one."""
    if path is None:
        return GENERAL_MIDI
    try:
        return load_drum_map(path)
    except OSError as error:
        raise CommandError(f"cannot read drum map {path}: {error.strerror or error}") from None
    except (TypeError, ValueError) as error:
        raise CommandError(f"bad drum map {error}") from None


def past_the_pads(pattern: DrumPattern) -> str | None:
    """A reminder that drums General MIDI puts past a stock kit's 16 pads need a pad of
    their own, or None if every drum the pattern plays is on one of those pads."""
    past = [
        (instrument, GENERAL_MIDI[instrument])
        for instrument, hits in pattern.tracks
        if hits and GENERAL_MIDI[instrument] not in PADS
    ]
    if not past:
        return None
    drums = " and ".join(instrument.value for instrument, _ in past)
    notes = " and ".join(f"{pitch_name(note)} ({note})" for _, note in past)
    if len(past) == 1:
        return (
            f"{drums} plays {notes}, past the 16 pads a Drum Rack shows at first: "
            "put a sound on that pad, or map it to another with --drum-map"
        )
    return (
        f"{drums} play {notes}, past the 16 pads a Drum Rack shows at first: "
        "put sounds on those pads, or map them to others with --drum-map"
    )


def _generate(args: argparse.Namespace) -> int:
    seed = choose_seed(args.seed)
    preset: Preset = pick_preset(args.style, seed) if args.preset is None else args.preset
    tempo: float = preset.default_tempo if args.bpm is None else args.bpm
    try:
        drum_map = chosen_drum_map(args.drum_map)
        pattern = play_preset(preset, seed, args.bars, swing=args.swing, rolls=args.rolls)
        target = _target(args.out, preset, seed)
        made = drums_name(preset, seed)  # the clip's name says how to make it again
        files = [
            (path, drums_midi(part, drum_map, clip_name, tempo))
            for path, part, clip_name in _parts(pattern, target, made, split=args.split)
        ]
        write_files(files, force=args.force)
    except CommandError as failure:
        return report(failure)
    for path, _ in files:
        print(f"Wrote {path}")
    summary = f"{preset.name}: {bars_text(args.bars)} at {tempo:g} BPM, seed {seed}"
    if args.seed is None:
        summary += f" (pass --seed {seed} with the same options to make it again)"
    print(summary)
    reminder = None if args.drum_map else past_the_pads(pattern)  # a map was made for its kit
    if reminder:
        print(reminder)
    return 0


def _add_list(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    parser = commands.add_parser(
        "list", help="list the presets", description="List the drum presets."
    )
    parser.add_argument("--style", type=style_named, help=f"only this style: {STYLE_NAMES}")
    parser.set_defaults(run=_list)


def _add_show(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    parser = commands.add_parser(
        "show",
        help="print a preset in step notation",
        description="Print a preset's step notation as written, before swing or rolls.",
        epilog=f"Step notation: {_NOTATION_KEY}.",
    )
    parser.add_argument(
        "preset", type=preset_named, help="a preset name from `musictools drums list`"
    )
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
        type=style_named,
        help=f"{STYLE_NAMES}; the seed picks one of the style's presets",
    )
    source.add_argument("--preset", type=preset_named, help="a preset from `musictools drums list`")
    parser.add_argument(
        "--bars",
        type=whole_number(1, MAX_BARS),
        default=DEFAULT_BARS,
        help=(
            f"length in bars; every 4th bar gets a fill, but in jersey-club "
            f"(default {DEFAULT_BARS})"
        ),
    )
    parser.add_argument(
        "--bpm",
        type=number(LOWEST_BPM, HIGHEST_BPM),
        help="tempo stored in the file (default: the middle of the preset's range)",
    )
    parser.add_argument(
        "--swing",
        type=whole_number(STRAIGHT, MAX_SWING),
        help=f"swing on 16ths, {STRAIGHT} (straight) to {MAX_SWING} (default: the style's)",
    )
    parser.add_argument(
        "--rolls",
        type=number(0, 1),
        help="share of closed hats turned into rolls, 0 to 1 (default: the style's)",
    )
    parser.add_argument(
        "--seed",
        type=whole_number(0),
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
        help=(
            "a .mid file, or a folder to put it in, made if it is not there "
            "(default: PRESET-SEED.mid in this folder)"
        ),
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
