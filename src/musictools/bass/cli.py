"""The `musictools bass` command: write 808 bass lines locked to a drum pattern's kicks."""

import argparse
from dataclasses import replace

from musictools.bass.line import (
    BASS_STYLES,
    HIGHEST_OCTAVE,
    LOWEST_OCTAVE,
    BassLine,
    BassSettings,
    generate_bass,
)
from musictools.command import (
    HIGHEST_BPM,
    LOWEST_BPM,
    STYLE_NAMES,
    CommandError,
    bars_text,
    choose_seed,
    file_targets,
    key_name,
    number,
    preset_named,
    progression,
    report,
    style_named,
    whole_number,
    write_files,
)
from musictools.drums.cli import DEFAULT_BARS, MAX_BARS
from musictools.drums.feel import play_preset
from musictools.drums.presets import Preset, pick_preset
from musictools.feel import MAX_SWING, STRAIGHT
from musictools.midi import Clip, midi_bytes
from musictools.theory import Key

MAX_COUNT = 100


def _key(text: str) -> Key:
    try:
        return Key.parse(text)
    except ValueError as error:
        raise argparse.ArgumentTypeError(str(error)) from None


def _density(text: str) -> float:
    share = number(0, 1)(text)
    if share == 0:
        raise argparse.ArgumentTypeError("must be more than 0 and at most 1, not 0")
    return share


def _settings(args: argparse.Namespace, preset: Preset) -> BassSettings:
    """The style's bass settings, with `--octave` and `--density` in place if given."""
    given = {
        name: value
        for name, value in (("octave", args.octave), ("density", args.density))
        if value is not None
    }
    return replace(BASS_STYLES[preset.style], **given)


def _name(preset: Preset, seed: int, key: Key, take: int) -> str:
    """What to call a bass line: its drums, which it sorts beside, its key and its take."""
    return f"{preset.name}-{seed}-808-{key_name(key)}-take-{take}"


def _exact(value: float) -> str:
    """A number as short as it can be written and still read back as the same value: a
    rolls setting rounded even in its 7th digit can change the drums' timing."""
    short = f"{value:g}"
    return short if float(short) == value else repr(value)


def _drums_command(args: argparse.Namespace, preset: Preset, seed: int) -> str:
    """The `drums generate` command that makes the drums the bass was made over, at the
    same tempo."""
    words = ["musictools drums generate", f"--preset {preset.name}", f"--seed {seed}"]
    if args.bars != DEFAULT_BARS:
        words.append(f"--bars {args.bars}")
    if args.bpm is not None:
        words.append(f"--bpm {_exact(args.bpm)}")
    if args.swing is not None:
        words.append(f"--swing {args.swing}")
    if args.rolls is not None:
        words.append(f"--rolls {_exact(args.rolls)}")
    return " ".join(words)


def _summary(args: argparse.Namespace, preset: Preset, seed: int, tempo: float) -> str:
    """What was made, as in "3 808 lines over trap-sparse-kick, seed 7: 4 bars each at
    145 BPM", and how to make it again if the seed was chosen."""
    count: int = args.count
    amount, noun, each, them = (
        ("", "line", "", "it") if count == 1 else (f"{count} ", "lines", " each", "them")
    )
    summary = (
        f"{amount}808 {noun} over {preset.name}, seed {seed}: "
        f"{bars_text(args.bars)}{each} at {tempo:g} BPM"
    )
    if args.seed is None:
        summary += f" (pass --seed {seed} with the same options to make {them} again)"
    return summary


def _lines(args: argparse.Namespace, preset: Preset, seed: int) -> list[tuple[int, BassLine]]:
    """Each take asked for, from `--take`, over the drums the preset and seed make."""
    drums = play_preset(preset, seed, args.bars, swing=args.swing, rolls=args.rolls)
    settings = _settings(args, preset)
    takes = range(args.take, args.take + args.count)
    try:
        return [
            (
                take,
                generate_bass(
                    drums, args.key, seed, take=take, settings=settings, chords=args.chords
                ),
            )
            for take in takes
        ]
    except ValueError as error:  # chords that do not fit the bars or the key
        raise CommandError(str(error)) from None


def _generate(args: argparse.Namespace) -> int:
    seed = choose_seed(args.seed)
    preset: Preset = pick_preset(args.style, seed) if args.preset is None else args.preset
    tempo: float = preset.default_tempo if args.bpm is None else args.bpm
    try:
        made = _lines(args, preset, seed)
        names = [_name(preset, seed, args.key, take) for take, _ in made]
        targets = file_targets(args.out, names)
        files = [
            (
                path,
                midi_bytes(
                    Clip(
                        line.clip.notes,
                        line.clip.length,
                        name=name,
                        tempo=tempo,
                        time_signature=line.clip.time_signature,
                    )
                ),
            )
            for path, name, (_, line) in zip(targets, names, made, strict=True)
        ]
        write_files(files, force=args.force)
    except CommandError as failure:
        return report(failure)
    for path, (take, line) in zip(targets, made, strict=True):
        chords = f" over {' '.join(map(str, line.chords))}" if line.chords else ""
        print(f"Wrote {path}: {line.key}{chords}, take {take}")
    print(_summary(args, preset, seed, tempo))
    print(f"Drums to match: {_drums_command(args, preset, seed)}")
    return 0


def _add_generate(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    parser = commands.add_parser(
        "generate",
        help="write 808 bass lines to MIDI files",
        description=(
            "Make an 808 bass line in a key that plays on the kicks of a drum pattern, and "
            "write it to a MIDI file ready to drag onto an 808 instrument in Ableton Live. "
            "The drums are made again from the options `drums generate` was given: the same "
            "--style or --preset, --seed, --bars, --swing and --rolls give the same kicks."
        ),
    )
    parser.add_argument(
        "--key",
        type=_key,
        required=True,
        help='a key such as "F# minor" or "C phrygian"',
    )
    drums = parser.add_mutually_exclusive_group(required=True)
    drums.add_argument(
        "--style",
        type=style_named,
        help=f"the drums' style, {STYLE_NAMES}; the seed picks the preset, as for drums",
    )
    drums.add_argument(
        "--preset", type=preset_named, help="the drums' preset, from `musictools drums list`"
    )
    parser.add_argument(
        "--seed",
        type=whole_number(0),
        help=(
            "the drums' seed, as `drums generate` printed it; the same seed and options make "
            "the same bass line (default: a new one, printed)"
        ),
    )
    parser.add_argument(
        "--bars",
        type=whole_number(1, MAX_BARS),
        default=DEFAULT_BARS,
        help=f"length in bars, as given to the drums (default {DEFAULT_BARS})",
    )
    parser.add_argument(
        "--swing",
        type=whole_number(STRAIGHT, MAX_SWING),
        help="the swing given to the drums, which moves their kicks (default: the style's)",
    )
    parser.add_argument(
        "--rolls",
        type=number(0, 1),
        help="the rolls given to the drums, which change their timing (default: the style's)",
    )
    parser.add_argument(
        "--chords",
        type=progression,
        metavar="PROGRESSION",
        help=(
            "chords whose roots to follow, one a bar, as numerals in the key, such as "
            '"i VI III VII", or as names, such as "F#m D A E"'
        ),
    )
    parser.add_argument(
        "--bpm",
        type=number(LOWEST_BPM, HIGHEST_BPM),
        help="tempo stored in the file (default: the middle of the preset's range)",
    )
    parser.add_argument(
        "--octave",
        type=whole_number(LOWEST_OCTAVE, HIGHEST_OCTAVE),
        help=(
            "the octave the roots sit in, C to B, where middle C is C3 (default 0: the "
            "33 to 62 Hz an 808 is usually tuned to)"
        ),
    )
    parser.add_argument(
        "--density",
        type=_density,
        help=(
            "share of kicks after the first in each bar that start a note, above 0 to 1 "
            "(default: the style's)"
        ),
    )
    parser.add_argument(
        "--take",
        type=whole_number(1),
        default=1,
        help="which bass line over these drums, from 1 (default 1)",
    )
    parser.add_argument(
        "--count",
        type=whole_number(1, MAX_COUNT),
        default=1,
        help=f"how many bass lines over the same drums, 1 to {MAX_COUNT}, one for each take "
        "up from --take (default 1)",
    )
    parser.add_argument(
        "--out",
        help=(
            "a .mid file, or a folder to put the bass lines in, made if it is not there "
            "(default: PRESET-SEED-808-KEY-take-TAKE.mid in this folder)"
        ),
    )
    parser.add_argument("--force", action="store_true", help="replace files already there")
    parser.set_defaults(run=_generate)


def add_parser(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Add `bass` and its subcommand to the top-level command."""
    parser = commands.add_parser(
        "bass",
        help="808 bass lines on a drum pattern's kicks",
        description="808 bass lines in a key, locked to the kicks of a drum pattern.",
    )
    subcommands = parser.add_subparsers(metavar="COMMAND", required=True)
    _add_generate(subcommands)
