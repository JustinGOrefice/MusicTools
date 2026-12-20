"""The `musictools melody` command: list the scales, or generate melodies as MIDI files."""

import argparse
import contextlib
from dataclasses import replace
from pathlib import Path

from musictools.command import (
    HIGHEST_BPM,
    LOWEST_BPM,
    STYLE_NAMES,
    CommandError,
    choose_seed,
    names_folder,
    number,
    report,
    style_named,
    whole_number,
    write_files,
)
from musictools.drums.presets import Style, presets_for
from musictools.melody.phrase import PHRASE_BARS
from musictools.melody.settings import MotifSettings
from musictools.melody.styles import MELODY_STYLES, Melody, generate_melody
from musictools.midi import Clip, midi_bytes
from musictools.theory import SCALES, Chord, Key, Numeral, parse_progression, parse_tonic

DEFAULT_BARS = 4
MAX_COUNT = 100
PLAIN_TEMPO = 90
"""The tempo of a melody in no style, a middling one for hip hop."""
LOWEST_OCTAVE, HIGHEST_OCTAVE = -2, 8
"""The octaves of the MIDI range, numbered as in Ableton Live, where middle C is C3."""


def _key(text: str) -> Key | str:
    """A key such as "F# minor", or a tonic on its own for the style to choose the scale."""
    with contextlib.suppress(ValueError):
        return parse_tonic(text)
    try:
        return Key.parse(text)
    except ValueError as error:
        raise argparse.ArgumentTypeError(str(error)) from None


def _chords(text: str) -> tuple[Chord | Numeral, ...]:
    """A progression, as numerals or chord names: which chords numerals name waits for
    the key, which a tonic alone leaves to the seed."""
    try:
        return parse_progression(text)
    except ValueError as error:
        raise argparse.ArgumentTypeError(str(error)) from None


def _bars(text: str) -> int:
    bars = whole_number(0)(text)
    if bars not in PHRASE_BARS:
        raise argparse.ArgumentTypeError(f"must be 4 or 8, not {bars}")
    return bars


def _density(text: str) -> float:
    share = number(0, 1)(text)
    if share == 0:
        raise argparse.ArgumentTypeError("must be more than 0, so that a note plays")
    return share


def _tempo(style: Style | None) -> int:
    """The style's tempo as its drums play it: every preset of a style shares a range."""
    return PLAIN_TEMPO if style is None else presets_for(style)[0].default_tempo


def _settings(args: argparse.Namespace) -> MotifSettings | None:
    """The style's motif settings with `--octave` and `--density` in place, if either is given."""
    given = {
        name: value
        for name, value in (("octave", args.octave), ("density", args.density))
        if value is not None
    }
    if not given:
        return None
    style: Style | None = args.style
    return replace(MotifSettings() if style is None else MELODY_STYLES[style].motif, **given)


def _name(melody: Melody, style: Style | None, seed: int) -> str:
    """What to call a melody: its key, style and seed, which make it again."""
    style_name = [] if style is None else [style.value]
    return "-".join([melody.key.tonic, *melody.key.scale.name.split(), *style_name, str(seed)])


def _targets(out: str | None, names: list[str]) -> list[Path]:
    """Where each melody goes.

    `--out` names a file if it ends in .mid, numbered -1, -2 and so on when there are
    several. Otherwise it names a folder, and each melody goes in it under its name.
    """
    if out is None:
        return [Path(f"{name}.mid") for name in names]
    path = Path(out)
    if names_folder(out):
        return [path / f"{name}.mid" for name in names]
    if len(names) == 1:
        return [path]
    return [path.with_stem(f"{path.stem}-{number}") for number in range(1, len(names) + 1)]


def _melodies(args: argparse.Namespace, first: int) -> list[tuple[str, Melody, int]]:
    """Each melody asked for, with its name and seed: one for each seed from `first`."""
    style: Style | None = args.style
    if style is None and isinstance(args.key, str):
        raise CommandError(
            f"give a scale with the tonic, as in --key '{args.key} minor', "
            "or a --style to choose one"
        )
    settings = _settings(args)
    made = []
    for seed in range(first, first + args.count):
        try:
            melody = generate_melody(
                style, args.key, seed, bars=args.bars, settings=settings, chords=args.chords
            )
        except ValueError as error:  # an octave outside MIDI, or chords that do not fit
            raise CommandError(str(error)) from None
        made.append((_name(melody, style, seed), melody, seed))
    return made


def _scales(_: argparse.Namespace) -> int:
    rows = [("SCALE", "IN C", "STYLES")]
    for scale in SCALES:
        choosing = [style.value for style in Style if scale in MELODY_STYLES[style].scales]
        rows.append((scale.name, " ".join(Key("C", scale).note_names()), ", ".join(choosing)))
    widths = [max(len(row[column]) for row in rows) for column in range(2)]
    for name, notes, styles in rows:
        print(f"{name.ljust(widths[0])}  {notes.ljust(widths[1])}  {styles}".rstrip())
    return 0


def _clip(melody: Melody, name: str, tempo: float) -> Clip:
    """The melody's clip as it is written to a file, with its name and a tempo."""
    clip = melody.clip
    return Clip(clip.notes, clip.length, name=name, tempo=tempo, time_signature=clip.time_signature)


def _summary(args: argparse.Namespace, first: int, tempo: float) -> str:
    """What was made, as in "5 trap melodies: 4 bars each at 145 BPM", and how to make it
    again if the seed was chosen."""
    count: int = args.count
    amount = "" if count == 1 else f"{count} "
    style = "" if args.style is None else f"{args.style} "
    noun, each, them = ("melody", "", "it") if count == 1 else ("melodies", " each", "them")
    summary = f"{amount}{style}{noun}: {args.bars} bars{each} at {tempo:g} BPM"
    if args.seed is None:
        summary += f" (pass --seed {first} with the same options to make {them} again)"
    return summary


def _generate(args: argparse.Namespace) -> int:
    first = choose_seed(args.seed)
    tempo: float = _tempo(args.style) if args.bpm is None else args.bpm
    try:
        made = _melodies(args, first)
        targets = _targets(args.out, [name for name, _, _ in made])
        files = [
            (path, midi_bytes(_clip(melody, name, tempo)))
            for path, (name, melody, _) in zip(targets, made, strict=True)
        ]
        write_files(files, force=args.force)
    except CommandError as failure:
        return report(failure)
    for path, (_, melody, seed) in zip(targets, made, strict=True):
        chords = f" over {' '.join(map(str, melody.chords))}" if melody.chords else ""
        print(f"Wrote {path}: {melody.key}{chords}, form {melody.form}, seed {seed}")
    print(_summary(args, first, tempo))
    return 0


def _add_scales(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    parser = commands.add_parser(
        "scales",
        help="list the scales",
        description="List the scales a key can have, with the styles that choose each.",
    )
    parser.set_defaults(run=_scales)


def _add_generate(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    parser = commands.add_parser(
        "generate",
        help="write melodies to MIDI files",
        description=(
            "Make a melody in a key, as a 4 or 8 bar loop, and write it to a MIDI file "
            "ready to drag onto an instrument in Ableton Live."
        ),
    )
    parser.add_argument(
        "--key",
        type=_key,
        required=True,
        help=(
            'a key such as "F# minor" or "C phrygian", or with --style just a tonic such as '
            "F#, for the style to choose the scale"
        ),
    )
    parser.add_argument(
        "--style",
        type=style_named,
        help=f"{STYLE_NAMES}; sets the register, rhythm and feel (default: none, played straight)",
    )
    parser.add_argument(
        "--chords",
        type=_chords,
        metavar="PROGRESSION",
        help=(
            'chords to follow, one a bar, as numerals in the key, such as "i VI III VII", '
            'or as names, such as "F#m D A E"'
        ),
    )
    parser.add_argument(
        "--bars",
        type=_bars,
        default=DEFAULT_BARS,
        help=f"length in bars, 4 or 8 (default {DEFAULT_BARS})",
    )
    parser.add_argument(
        "--bpm",
        type=number(LOWEST_BPM, HIGHEST_BPM),
        help=f"tempo stored in the file (default: the style's, or {PLAIN_TEMPO})",
    )
    parser.add_argument(
        "--octave",
        type=whole_number(LOWEST_OCTAVE, HIGHEST_OCTAVE),
        help="the octave of the lowest tonic, where middle C is C3 (default: the style's)",
    )
    parser.add_argument(
        "--density",
        type=_density,
        help="share of grid steps that start a note, above 0 to 1 (default: the style's)",
    )
    parser.add_argument(
        "--seed",
        type=whole_number(0),
        help="the same seed and options make the same melody (default: a new one, printed)",
    )
    parser.add_argument(
        "--count",
        type=whole_number(1, MAX_COUNT),
        default=1,
        help=f"how many melodies, 1 to {MAX_COUNT}, one for each seed up from --seed (default 1)",
    )
    parser.add_argument(
        "--out",
        help=(
            "a .mid file, or a folder to put the melodies in, made if it is not there "
            "(default: KEY-STYLE-SEED.mid in this folder)"
        ),
    )
    parser.add_argument("--force", action="store_true", help="replace files already there")
    parser.set_defaults(run=_generate)


def add_parser(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Add `melody` and its subcommands to the top-level command."""
    parser = commands.add_parser(
        "melody",
        help="melodies in a key",
        description="Melodies in a key: list the scales, or generate MIDI files.",
    )
    subcommands = parser.add_subparsers(metavar="COMMAND", required=True)
    _add_generate(subcommands)
    _add_scales(subcommands)
