"""Command-line entry point: `musictools COMMAND ...`."""

import argparse
from collections.abc import Callable, Sequence

from musictools import __version__
from musictools.bass import cli as bass
from musictools.beat import cli as beat
from musictools.drums import cli as drums
from musictools.melody import cli as melody


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="musictools",
        description="Tools for making hip hop beats. Each writes MIDI files to drag into a DAW.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(metavar="COMMAND", required=True)
    beat.add_parser(commands)
    drums.add_parser(commands)
    melody.add_parser(commands)
    bass.add_parser(commands)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    run: Callable[[argparse.Namespace], int] = args.run
    return run(args)
