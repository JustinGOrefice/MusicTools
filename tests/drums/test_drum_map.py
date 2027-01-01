from pathlib import Path

import pytest

from musictools.drums import GENERAL_MIDI, PADS, DrumMap, Instrument, load_drum_map

KICK, SNARE, HAT = Instrument.KICK, Instrument.SNARE, Instrument.CLOSED_HAT


def test_general_midi_covers_every_instrument() -> None:
    assert GENERAL_MIDI.missing(Instrument) == []
    assert GENERAL_MIDI[KICK] == 36
    assert GENERAL_MIDI[SNARE] == 38
    assert GENERAL_MIDI[Instrument.CLAP] == 39
    assert GENERAL_MIDI[HAT] == 42
    assert GENERAL_MIDI[Instrument.OPEN_HAT] == 46
    assert GENERAL_MIDI[Instrument.CRASH] == 49
    assert GENERAL_MIDI[Instrument.TAMBOURINE] == 54
    assert GENERAL_MIDI[Instrument.COWBELL] == 56
    assert GENERAL_MIDI[Instrument.SHAKER] == 70  # maracas


def test_general_midi_fits_a_16_pad_kit_but_for_hand_percussion() -> None:
    # Ableton's Drum Rack shows 16 pads from C1 (36) to D#2 (51). The hand percussion
    # #15 added keeps its General MIDI notes, past them.
    hand = {Instrument.TAMBOURINE, Instrument.COWBELL, Instrument.SHAKER}
    outside = {instrument for instrument, note in GENERAL_MIDI.notes if note not in PADS}

    assert range(36, 52) == PADS
    assert outside == hand


def test_a_map_takes_numbers_or_note_names() -> None:
    drum_map = DrumMap({KICK: "C1", SNARE: 40, HAT: "F#1"})

    assert (drum_map[KICK], drum_map[SNARE], drum_map[HAT]) == (36, 40, 42)
    assert KICK in drum_map
    assert Instrument.CRASH not in drum_map
    assert drum_map.missing([KICK, Instrument.CRASH, Instrument.RIM]) == [
        Instrument.CRASH,
        Instrument.RIM,
    ]


@pytest.mark.parametrize(
    ("notes", "error", "message"),
    [
        ({KICK: 128}, ValueError, "kick: note must be from 0 to 127"),
        ({KICK: -1}, ValueError, "kick: note must be from 0 to 127"),
        ({KICK: "H1"}, ValueError, "kick: 'H1' is not a note name"),
        ({KICK: 36.0}, TypeError, "kick: a note must be a MIDI number or a name"),
        ({KICK: True}, TypeError, "kick: a note must be a MIDI number or a name"),
        ({"kick": 36}, TypeError, "keyed by Instrument"),
    ],
)
def test_bad_maps_are_refused(
    notes: dict[object, object], error: type[Exception], message: str
) -> None:
    with pytest.raises(error, match=message):
        DrumMap(notes)  # type: ignore[arg-type]


def write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "kit.toml"
    path.write_text(text, encoding="utf-8")
    return path


def test_load_a_custom_map(tmp_path: Path) -> None:
    path = write(
        tmp_path, '# my kit\nkick = 48\nsnare = "D2"\nhat = "F#2"\nopen-hat = 58\ncowbell = "D#2"\n'
    )
    drum_map = load_drum_map(path)

    assert drum_map == DrumMap({KICK: 48, SNARE: 50, HAT: 54, Instrument.OPEN_HAT: 58,
                                Instrument.COWBELL: 51})  # fmt: skip
    assert drum_map.missing([KICK, Instrument.CLAP]) == [Instrument.CLAP]


@pytest.mark.parametrize(
    ("text", "error", "message"),
    [
        ("kick = ", ValueError, r"kit\.toml: not valid TOML"),
        ("gong = 56", ValueError, r"kit\.toml: unknown instrument 'gong'; choose one of"),
        ("kick = 200", ValueError, r"kit\.toml: kick: note must be from 0 to 127"),
        ("kick = true", TypeError, r"kit\.toml: kick: a note must be"),
        ("kick = 36.5", TypeError, r"kit\.toml: kick: a note must be"),
        ("[kick]\nnote = 36", TypeError, r"kit\.toml: kick: a note must be"),
        ('snare = "Z9"', ValueError, r"kit\.toml: snare: 'Z9' is not a note name"),
        ("kick = 36\nKick = 35", ValueError, r"kit\.toml: kick is mapped twice \('Kick'"),
        ('hat = 42\n"hat " = 44', ValueError, r"kit\.toml: hat is mapped twice \('hat '"),
    ],
)
def test_bad_map_files_name_the_file_and_the_problem(
    tmp_path: Path, text: str, error: type[Exception], message: str
) -> None:
    with pytest.raises(error, match=message):
        load_drum_map(write(tmp_path, text))


@pytest.mark.parametrize("encoding", ["utf-16", "latin-1"])
def test_a_map_file_that_is_not_utf_8_is_named(tmp_path: Path, encoding: str) -> None:
    path = tmp_path / "kit.toml"
    path.write_bytes("kick = 36  # caf\u00e9\n".encode(encoding))

    with pytest.raises(ValueError, match=r"kit\.toml: not UTF-8 text, which TOML has to be$"):
        load_drum_map(path)


@pytest.mark.parametrize("newline", ["\n", "\r\n"])
def test_a_map_file_can_start_with_a_byte_order_mark(tmp_path: Path, newline: str) -> None:
    # As Windows PowerShell 5.1 saves one with `Set-Content -Encoding utf8`.
    path = tmp_path / "kit.toml"
    path.write_bytes(b"\xef\xbb\xbf" + f'kick = 36{newline}snare = "D1"{newline}'.encode())

    assert load_drum_map(path) == DrumMap({KICK: 36, SNARE: 38})


def test_a_missing_map_file_is_reported(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        load_drum_map(tmp_path / "nope.toml")
