"""The `musictools beat` command: write drums, an 808 line and a melody that belong together."""

import argparse
from dataclasses import dataclass
from pathlib import Path

from musictools.bass.cli import bass_name
from musictools.bass.line import BASS_STYLES, BassLine, generate_bass
from musictools.command import (
    HIGHEST_BPM,
    LOWEST_BPM,
    CommandError,
    bars_text,
    choose_seed,
    command_text,
    key_name,
    named_midi,
    names_folder,
    number,
    preset_named,
    progression,
    report,
    style_named,
    whole_number,
    write_files,
)
from musictools.drums.cli import chosen_drum_map, drums_midi, drums_name, past_the_pads
from musictools.drums.drum_map import DrumMap
from musictools.drums.feel import play_preset
from musictools.drums.pattern import DrumPattern
from musictools.drums.presets import STYLE_NAMES, Preset, pick_preset
from musictools.melody.cli import DEFAULT_BARS, key_or_tonic, loop_bars, melody_name
from musictools.melody.styles import Melody, generate_melody
from musictools.theory import Key

_TAKE = 1  # the 808 is the first take over its drums, as `bass generate` makes by default


@dataclass(frozen=True, slots=True)
class _Beat:
    """The three parts, and the preset and seed that made them."""

    preset: Preset
    seed: int
    drums: DrumPattern
    bass: BassLine
    melody: Melody

    @property
    def key(self) -> Key:
        return self.melody.key


def _chords(text: str) -> str:
    """An option type for a progression, kept as it was typed to go in the commands printed."""
    progression(text)
    return " ".join(text.split())


def _folder(text: str) -> str:
    """An option type for a folder to put beats in."""
    if not names_folder(text):
        raise argparse.ArgumentTypeError(f"a beat is three files, so name a folder, not {text}")
    return text


def _make(args: argparse.Namespace, seed: int) -> _Beat:
    """The three parts. The melody comes first: from a tonic alone, its style and the seed
    choose the scale, and the bass has to play in it."""
    preset: Preset = pick_preset(args.style, seed) if args.preset is None else args.preset
    style = preset.style
    drums = play_preset(preset, seed, args.bars)
    try:
        melody = generate_melody(style, args.key, seed, bars=args.bars, chords=args.chords)
        bass = generate_bass(
            drums, melody.key, seed, take=_TAKE, settings=BASS_STYLES[style], chords=args.chords
        )
    except ValueError as error:  # chords that do not fit the bars or the key
        raise CommandError(str(error)) from None
    return _Beat(preset, seed, drums, bass, melody)


def _files(beat: _Beat, drum_map: DrumMap, tempo: float) -> dict[str, bytes]:
    """Each part's file, by its name in the beat's folder. The track inside has the name that
    the part's own command gives it, so the files are the same."""
    preset, seed = beat.preset, beat.seed
    return {
        "drums.mid": drums_midi(beat.drums, drum_map, drums_name(preset, seed), tempo),
        "808.mid": named_midi(beat.bass.clip, bass_name(preset, seed, beat.key, _TAKE), tempo),
        "melody.mid": named_midi(
            beat.melody.clip, melody_name(beat.melody, preset.style, seed), tempo
        ),
    }


def _commands(args: argparse.Namespace, beat: _Beat) -> list[str]:
    """The command that makes each part again on its own."""
    preset = {"preset": beat.preset.name}
    key = {"key": f"{beat.key}"}
    shared = {
        "seed": beat.seed,
        "bars": None if args.bars == DEFAULT_BARS else args.bars,
        "bpm": args.bpm,
    }
    drum_map = {"drum-map": None if args.drum_map is None else str(args.drum_map)}
    chords = {"chords": args.chords}
    return [
        command_text("drums generate", preset | shared | drum_map),
        command_text("bass generate", key | preset | shared | chords),
        command_text("melody generate", key | {"style": beat.preset.style.value} | shared | chords),
    ]


def _generate(args: argparse.Namespace) -> int:
    seed = choose_seed(args.seed)
    try:
        drum_map = chosen_drum_map(args.drum_map)
        beat = _make(args, seed)
        tempo: float = beat.preset.default_tempo if args.bpm is None else args.bpm
        folder = Path(args.out, f"{drums_name(beat.preset, seed)}-{key_name(beat.key)}")
        files = [(folder / name, data) for name, data in _files(beat, drum_map, tempo).items()]
        write_files(files, force=args.force)
    except CommandError as failure:
        return report(failure)
    for path, _ in files:
        print(f"Wrote {path}")
    chords = f" over {' '.join(map(str, beat.melody.chords))}" if beat.melody.chords else ""
    summary = (
        f"{beat.preset.name} beat in {beat.key}{chords}: "
        f"{bars_text(args.bars)} at {tempo:g} BPM, seed {seed}"
    )
    if args.seed is None:
        summary += f" (pass --seed {seed} with the same options to make it again)"
    print(summary)
    reminder = None if args.drum_map else past_the_pads(beat.drums)  # a map was made for its kit
    if reminder:
        print(reminder)
    print(
        "One command for each part. "
        "For another melody, change its --seed; for another 808, add --take 2:"
    )
    for command in _commands(args, beat):
        print(f"  {command}")
    return 0


def _add_generate(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    parser = commands.add_parser(
        "generate",
        help="write a beat's drums, 808 and melody to MIDI files",
        description=(
            "Make drums, an 808 bass line on their kicks and a melody, in one key and at one "
            "tempo and length, and write each to a MIDI file in a folder of their own, ready "
            "to drag onto three tracks in Ableton Live."
        ),
    )
    parser.add_argument(
        "--key",
        type=key_or_tonic,
        required=True,
        help=(
            'a key such as "F# minor" or "C phrygian", or just a tonic such as F#, for the '
            "style to choose the scale"
        ),
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument(
        "--style",
        type=style_named,
        help=f"{STYLE_NAMES}; the seed picks one of the style's drum presets",
    )
    source.add_argument(
        "--preset",
        type=preset_named,
        help="a drum preset from `musictools drums list`, whose style the 808 and melody take",
    )
    parser.add_argument(
        "--chords",
        type=_chords,
        metavar="PROGRESSION",
        help=(
            "chords for the 808 and melody to follow, one a bar, as numerals in the key, such "
            'as "i VI III VII", or as names, such as "F#m D A E"'
        ),
    )
    parser.add_argument(
        "--bars",
        type=loop_bars,
        default=DEFAULT_BARS,
        help=f"length in bars, 4 or 8 (default {DEFAULT_BARS})",
    )
    parser.add_argument(
        "--bpm",
        type=number(LOWEST_BPM, HIGHEST_BPM),
        help="tempo stored in the files (default: the middle of the preset's range)",
    )
    parser.add_argument(
        "--seed",
        type=whole_number(0),
        help="the same seed and options make the same beat (default: a new one, printed)",
    )
    parser.add_argument(
        "--drum-map",
        type=Path,
        metavar="TOML",
        help="a file of `instrument = note` lines for your kit (default: General MIDI)",
    )
    parser.add_argument(
        "--out",
        type=_folder,
        default="",
        metavar="FOLDER",
        help=(
            "a folder to put the beat's folder in, made if it is not there (default: this "
            "folder); the beat's folder is PRESET-SEED-KEY"
        ),
    )
    parser.add_argument("--force", action="store_true", help="replace files already there")
    parser.set_defaults(run=_generate)


def add_parser(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Add `beat` and its subcommand to the top-level command."""
    parser = commands.add_parser(
        "beat",
        help="drums, an 808 line and a melody that match",
        description="Whole beats: drums, an 808 bass line and a melody that belong together.",
    )
    subcommands = parser.add_subparsers(metavar="COMMAND", required=True)
    _add_generate(subcommands)
