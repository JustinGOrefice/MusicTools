import shlex
from fractions import Fraction

import pytest

from musictools.command import command_text, named_midi
from musictools.midi import Clip, Note, midi_bytes


def test_a_command_leaves_out_options_that_are_none() -> None:
    command = command_text("drums generate", {"preset": "lofi-rim", "seed": 7, "bpm": None})

    assert command == "musictools drums generate --preset lofi-rim --seed 7"


@pytest.mark.parametrize(
    ("value", "typed"),
    [
        ("boom-bap", "boom-bap"),
        ("maps/kit.toml", "maps/kit.toml"),
        ("F# minor", '"F# minor"'),
        ("#kit.toml", '"#kit.toml"'),  # a comment without quotes
        (r"C:\maps\kit.toml", r'"C:\maps\kit.toml"'),  # a POSIX shell drops bare backslashes
        ("", '""'),
        ("$kits/kit.toml", "'$kits/kit.toml'"),  # double quotes would put a variable in
        ("kit!.toml", "'kit!.toml'"),
        ("`kit`.toml", "'`kit`.toml'"),
        ('7" kit.toml', "'7\" kit.toml'"),
        ("Jo's kit!.toml", '"Jo\'s kit!.toml"'),
        (0, "0"),
        (1_000_000, "1000000"),
        (12345678901, "12345678901"),
        (90.0, "90"),
        (142.37, "142.37"),
        (0.1234567891234, "0.1234567891234"),
    ],
)
def test_a_value_is_typed_so_that_it_reads_back_the_same(value: str | float, typed: str) -> None:
    command = command_text("x", {"y": value})

    assert command == f"musictools x --y {typed}"
    read = shlex.split(command)[-1]
    assert (read if isinstance(value, str) else float(read)) == value


@pytest.mark.parametrize(
    ("value", "typed"),
    [("-i-VI-", "=-i-VI-"), ("-my kit.toml", '="-my kit.toml"'), (-1, "=-1")],
)
def test_a_value_that_starts_with_a_dash_is_joined_to_its_option(
    value: str | int, typed: str
) -> None:
    command = command_text("x", {"y": value})

    assert command == f"musictools x --y{typed}"
    assert shlex.split(command)[-1] == f"--y={value}"


def test_a_named_clip_keeps_its_notes_length_and_time_signature() -> None:
    notes = [Note(60, 0, 1), Note(64, Fraction(1, 3), 2)]
    clip = Clip(notes, 4, time_signature=(3, 4))

    assert named_midi(clip, "riff", 95.5) == midi_bytes(
        Clip(notes, 4, name="riff", tempo=95.5, time_signature=(3, 4))
    )
