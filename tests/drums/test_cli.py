import errno
import os
import re
from dataclasses import replace
from pathlib import Path

import mido
import pytest

from musictools.cli import main
from musictools.drums import (
    GENERAL_MIDI,
    PRESETS,
    STYLE_FEELS,
    DrumMap,
    DrumPattern,
    Feel,
    Hit,
    Instrument,
    Preset,
    Style,
    apply_feel,
    get_preset,
    parse_pattern,
    presets_for,
    to_clip,
)
from musictools.drums.cli import _past_the_pads, _split
from musictools.midi import TICKS_PER_BEAT, midi_bytes


def drums(*argv: str) -> int:
    return main(["drums", *argv])


def usage_error(capsys: pytest.CaptureFixture[str], *argv: str) -> str:
    """Run a command that argparse refuses, and return what it printed."""
    with pytest.raises(SystemExit) as exit_:
        drums(*argv)
    assert exit_.value.code == 2
    return capsys.readouterr().err


def played(  # noqa: PLR0913  (each mirrors a command-line option)
    name: str,
    seed: int,
    *,
    bars: int = 4,
    feel: Feel | None = None,
    tempo: float | None = None,
    drum_map: DrumMap = GENERAL_MIDI,
) -> bytes:
    """The file `generate` should write for these options."""
    preset = get_preset(name)
    pattern = apply_feel(preset.pattern, feel or STYLE_FEELS[preset.style], seed, bars)
    return midi_bytes(
        to_clip(
            pattern,
            drum_map,
            name=f"{name}-{seed}",
            tempo=preset.default_tempo if tempo is None else tempo,
        )
    )


def notes_in(path: Path) -> list[tuple[int, int, int]]:
    """Every note in a MIDI file, as (tick, pitch, velocity)."""
    tick, found = 0, []
    for message in mido.MidiFile(path).tracks[0]:
        tick += message.time
        if message.type == "note_on" and message.velocity:
            found.append((tick, message.note, message.velocity))
    return found


def length_of(path: Path) -> int:
    return sum(message.time for message in mido.MidiFile(path).tracks[0])


def tempo_of(path: Path) -> int:
    (tempo,) = [m.tempo for m in mido.MidiFile(path).tracks[0] if m.type == "set_tempo"]
    return int(tempo)


@pytest.fixture
def here(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.chdir(tmp_path)
    return tmp_path


# Listing presets


def test_list_names_every_preset(capsys: pytest.CaptureFixture[str]) -> None:
    assert drums("list") == 0
    header, *rows = capsys.readouterr().out.splitlines()

    assert header.split() == ["NAME", "STYLE", "BPM", "DESCRIPTION"]
    assert [row.split()[0] for row in rows] == [preset.name for preset in PRESETS]


def test_list_gives_style_tempo_and_description(capsys: pytest.CaptureFixture[str]) -> None:
    drums("list")
    lines = capsys.readouterr().out.splitlines()
    descriptions = ["DESCRIPTION", *(preset.description for preset in PRESETS)]
    starts = {line.index(text) for line, text in zip(lines, descriptions, strict=True)}
    trap = next(line for line in lines if line.startswith("trap-sparse-kick "))

    assert trap.split()[1:3] == ["trap", "130-160"]
    assert trap.endswith("  " + get_preset("trap-sparse-kick").description)
    assert len(starts) == 1  # the descriptions line up


@pytest.mark.parametrize(
    ("name", "style"),
    [
        ("trap", Style.TRAP),
        ("Boom Bap", Style.BOOM_BAP),
        ("lo-fi", Style.LOFI),
        ("drill", Style.DRILL),
    ],
)
def test_list_one_style(capsys: pytest.CaptureFixture[str], name: str, style: Style) -> None:
    assert drums("list", "--style", name) == 0
    rows = capsys.readouterr().out.splitlines()[1:]

    assert [row.split()[0] for row in rows] == [preset.name for preset in presets_for(style)]


def test_list_refuses_an_unknown_style(capsys: pytest.CaptureFixture[str]) -> None:
    error = usage_error(capsys, "list", "--style", "dubstep")

    assert "unknown style 'dubstep'; choose one of: boom-bap, trap, drill, lofi" in error


# Showing a preset


@pytest.mark.parametrize("preset", PRESETS, ids=lambda preset: preset.name)
def test_show_prints_the_notation_as_written(
    capsys: pytest.CaptureFixture[str], preset: Preset
) -> None:
    assert drums("show", preset.name) == 0
    heading, description, blank, *notation = capsys.readouterr().out.splitlines()

    assert heading.startswith(f"{preset.name}: {preset.style}, {preset.tempo[0]}-")
    assert (description, blank) == (preset.description, "")
    assert "\n".join(notation) == preset.notation
    assert parse_pattern("\n".join(notation), preset.steps_per_bar) == preset.pattern


def test_show_says_how_the_groove_is_counted(capsys: pytest.CaptureFixture[str]) -> None:
    for name in ("boom-bap-classic", "trap-sixteenth-hats", "drill-open-hat"):
        drums("show", name)
    headings = [line for line in capsys.readouterr().out.splitlines() if ": " in line]

    assert headings == [
        "boom-bap-classic: boom-bap, 85-95 BPM, 2 bars",
        "trap-sixteenth-hats: trap, 130-160 BPM counted in half time, 1 bar",
        "drill-open-hat: drill, 140-150 BPM counted in half time, 2 bars",
    ]


def test_show_refuses_an_unknown_preset(capsys: pytest.CaptureFixture[str]) -> None:
    assert "unknown preset 'trap-basic'; choose one of: boom-bap-classic" in usage_error(
        capsys, "show", "trap-basic"
    )


def test_show_help_explains_the_notation(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        drums("show", "--help")

    assert "x hit, X accent, o ghost, . rest" in capsys.readouterr().out


# Generating, and what is played


def test_generate_a_preset(here: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert drums("generate", "--preset", "boom-bap-classic", "--seed", "7") == 0
    written = here / "boom-bap-classic-7.mid"

    assert written.read_bytes() == played("boom-bap-classic", 7)
    assert capsys.readouterr().out.splitlines() == [
        "Wrote boom-bap-classic-7.mid",
        "boom-bap-classic: 4 bars at 90 BPM, seed 7",
    ]
    assert length_of(written) == 16 * TICKS_PER_BEAT
    assert tempo_of(written) == round(60_000_000 / 90)
    assert {m.channel for m in mido.MidiFile(written).tracks[0] if hasattr(m, "channel")} == {9}


def test_generate_a_style_lets_the_seed_pick_the_preset(here: Path) -> None:
    trap = presets_for(Style.TRAP)
    for seed in range(6):
        assert drums("generate", "--style", "trap", "--seed", str(seed)) == 0
        preset = trap[seed % len(trap)].name
        assert (here / f"{preset}-{seed}.mid").read_bytes() == played(preset, seed)

    assert len({path.name.rsplit("-", 1)[0] for path in here.iterdir()}) == len(trap)


def test_generate_without_a_seed_prints_one_that_makes_it_again(
    here: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert drums("generate", "--preset", "lofi-rim") == 0
    out = capsys.readouterr().out
    again = r"seed (\d+) \(pass --seed \1 with the same options to make it again\)$"
    seed = re.search(again, out, re.MULTILINE)
    assert seed

    drums("generate", "--preset", "lofi-rim", "--seed", seed[1], "--out", "again.mid")
    assert (here / f"lofi-rim-{seed[1]}.mid").read_bytes() == (here / "again.mid").read_bytes()


def test_a_chosen_seed_is_short(here: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("secrets.randbelow", lambda limit: limit - 1)
    drums("generate", "--preset", "lofi-rim")

    assert [path.name for path in here.iterdir()] == ["lofi-rim-9999.mid"]


@pytest.mark.parametrize("bars", [1, 2, 3, 7, 256])
def test_generate_bars(here: Path, capsys: pytest.CaptureFixture[str], bars: int) -> None:
    drums("generate", "--preset", "drill-open-hat", "--seed", "3", "--bars", str(bars))
    written = here / "drill-open-hat-3.mid"

    assert length_of(written) == bars * 4 * TICKS_PER_BEAT
    assert written.read_bytes() == played("drill-open-hat", 3, bars=bars)
    assert f": {bars} bar{'s' if bars > 1 else ''} at 145 BPM," in capsys.readouterr().out


def test_generate_bpm_sets_only_the_tempo(here: Path, capsys: pytest.CaptureFixture[str]) -> None:
    drums("generate", "--preset", "trap-open-hat", "--seed", "5", "--bpm", "92.5")
    written = here / "trap-open-hat-5.mid"

    assert tempo_of(written) == round(60_000_000 / 92.5)
    assert written.read_bytes() == played("trap-open-hat", 5, tempo=92.5)
    assert "at 92.5 BPM" in capsys.readouterr().out


@pytest.mark.parametrize("swing", ["50", "66", "75"])
def test_generate_swing_replaces_the_styles(here: Path, swing: str) -> None:
    drums("generate", "--preset", "lofi-dusty", "--seed", "3", "--swing", swing)
    feel = replace(STYLE_FEELS[Style.LOFI], swing=int(swing))

    assert (here / "lofi-dusty-3.mid").read_bytes() == played("lofi-dusty", 3, feel=feel)


def test_generate_rolls_replaces_the_styles(here: Path) -> None:
    for rolls in (0, 1):
        drums("generate", "--preset", "trap-sparse-kick", "--seed", "4", "--rolls", str(rolls),
              "--out", f"{rolls}.mid")  # fmt: skip
        feel = replace(STYLE_FEELS[Style.TRAP], rolls=rolls)
        expected = played("trap-sparse-kick", 4, feel=feel)
        assert (here / f"{rolls}.mid").read_bytes() == expected
    hat = GENERAL_MIDI[Instrument.CLOSED_HAT]
    plain, rolled = ([n for n in notes_in(here / f"{r}.mid") if n[1] == hat] for r in (0, 1))

    assert all(tick % (TICKS_PER_BEAT // 2) == 0 for tick, _, _ in plain)  # 8ths, no rolls
    assert len(rolled) > len(plain)


# Generating with bad options


@pytest.mark.parametrize(
    ("option", "value", "message"),
    [
        ("--bars", "0", "must be from 1 to 256, not 0"),
        ("--bars", "257", "must be from 1 to 256, not 257"),
        ("--bars", "two", "'two' is not a whole number"),
        ("--bpm", "19", "must be from 20 to 999, not 19"),
        ("--bpm", "1000", "must be from 20 to 999, not 1000"),
        ("--bpm", "fast", "'fast' is not a number"),
        ("--bpm", "nan", "must be from 20 to 999, not nan"),
        ("--swing", "49", "must be from 50 to 75, not 49"),
        ("--swing", "76", "must be from 50 to 75, not 76"),
        ("--swing", "60.5", "'60.5' is not a whole number"),
        ("--rolls", "-0.1", "must be from 0 to 1, not -0.1"),
        ("--rolls", "1.5", "must be from 0 to 1, not 1.5"),
        ("--seed", "-1", "must be 0 or more, not -1"),
        ("--preset", "trap-basic", "unknown preset 'trap-basic'"),
    ],
)
def test_generate_refuses_a_bad_value(
    here: Path, capsys: pytest.CaptureFixture[str], option: str, value: str, message: str
) -> None:
    source = ["--style", "trap"] if option != "--preset" else []
    error = usage_error(capsys, "generate", *source, option, value)

    assert f"argument {option}: {message}" in error
    assert not list(here.iterdir())


def test_generate_refuses_an_unknown_style(here: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert "argument --style: unknown style 'dubstep'" in usage_error(
        capsys, "generate", "--style", "dubstep"
    )


@pytest.mark.parametrize(
    "source", [[], ["--style", "trap", "--preset", "trap-open-hat"]], ids=["neither", "both"]
)
def test_generate_needs_a_style_or_a_preset(
    here: Path, capsys: pytest.CaptureFixture[str], source: list[str]
) -> None:
    error = usage_error(capsys, "generate", *source)

    assert "--style" in error
    assert "--preset" in error
    assert not list(here.iterdir())


# Generating with a drum map


def test_generate_with_a_drum_map(here: Path) -> None:
    (here / "kit.toml").write_bytes(b'kick = "C2"\nsnare = "D2"\nhat = 54\nopen-hat = "A#2"\n')
    drums("generate", "--preset", "boom-bap-classic", "--seed", "2", "--drum-map", "kit.toml")
    kit = DrumMap({Instrument.KICK: 48, Instrument.SNARE: 50, Instrument.CLOSED_HAT: 54,
                   Instrument.OPEN_HAT: 58})  # fmt: skip

    written = (here / "boom-bap-classic-2.mid").read_bytes()
    assert written == played("boom-bap-classic", 2, drum_map=kit)
    assert written != played("boom-bap-classic", 2)


def test_generate_refuses_a_drum_map_missing_a_drum(
    here: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (here / "kit.toml").write_bytes(b"kick = 36\nsnare = 38\n")
    argv = ["generate", "--preset", "boom-bap-classic", "--drum-map", "kit.toml", "--bars", "2"]

    assert drums(*argv) == 1
    assert capsys.readouterr().err == (
        "musictools: error: the drum map has no note for hat; add them to the map\n"
    )
    assert [path.name for path in here.iterdir()] == ["kit.toml"]


@pytest.mark.parametrize(
    ("contents", "message"),
    [
        (None, "cannot read drum map missing.toml: No such file or directory"),
        (b"kick = = 36\n", "bad drum map missing.toml: not valid TOML"),
        (b"\xff\xfe", "bad drum map missing.toml: not UTF-8 text"),
        (b"gong = 56\n", "bad drum map missing.toml: unknown instrument 'gong'"),
        (b"kick = true\n", "bad drum map missing.toml: "),
    ],
)
def test_generate_reports_a_bad_drum_map(
    here: Path, capsys: pytest.CaptureFixture[str], contents: bytes | None, message: str
) -> None:
    if contents is not None:
        (here / "missing.toml").write_bytes(contents)

    assert drums("generate", "--style", "lofi", "--drum-map", "missing.toml") == 1
    assert capsys.readouterr().err.startswith(f"musictools: error: {message}")
    assert not list(here.glob("*.mid"))


def test_generate_says_when_a_drum_is_past_the_pads_of_a_stock_kit(
    here: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reminder = (
        "cowbell plays G#2 (56), past the 16 pads a Drum Rack shows at first: "
        "put a sound on that pad, or map it to another with --drum-map"
    )

    assert drums("generate", "--preset", "memphis-cowbell-riff", "--seed", "3") == 0
    assert capsys.readouterr().out.splitlines() == [
        "Wrote memphis-cowbell-riff-3.mid",
        "memphis-cowbell-riff: 4 bars at 140 BPM, seed 3",
        reminder,
    ]
    assert 56 in {pitch for _, pitch, _ in notes_in(here / "memphis-cowbell-riff-3.mid")}


def test_no_reminder_when_every_drum_is_on_a_pad_or_a_map_is_given(
    here: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    kit = "kick = 36\nsnare = 38\nclap = 39\nhat = 42\nopen-hat = 46\ncowbell = 56\n"
    (here / "kit.toml").write_text(kit, encoding="utf-8")

    drums("generate", "--preset", "memphis-cowbell-riff", "--seed", "3", "--drum-map", "kit.toml")
    drums("generate", "--preset", "boom-bap-classic", "--seed", "3")
    lines = capsys.readouterr().out.splitlines()

    assert len(lines) == 4
    assert not any("past the 16 pads" in line for line in lines)


def test_the_reminder_names_every_drum_past_the_pads_that_plays() -> None:
    pattern = parse_pattern("kick x...\ntambourine ..x.\ncowbell x...\nshaker ....", 4)

    assert _past_the_pads(pattern) == (
        "tambourine and cowbell play F#2 (54) and G#2 (56), past the 16 pads a Drum Rack "
        "shows at first: put sounds on those pads, or map them to others with --drum-map"
    )


# Generating, and where files go


def test_generate_does_not_replace_a_file_without_force(
    here: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (here / "beat.mid").write_bytes(b"keep")
    argv = ["generate", "--preset", "lofi-sleepy", "--seed", "1", "--out", "beat.mid"]

    assert drums(*argv) == 1
    assert capsys.readouterr().err == (
        "musictools: error: beat.mid already exists; pass --force to replace it\n"
    )
    assert (here / "beat.mid").read_bytes() == b"keep"

    assert drums(*argv, "--force") == 0
    assert (here / "beat.mid").read_bytes() == played("lofi-sleepy", 1)


@pytest.mark.parametrize("out", ["beats", "beats/", f"beats{os.sep}"])
def test_generate_into_a_folder(here: Path, capsys: pytest.CaptureFixture[str], out: str) -> None:
    (here / "beats").mkdir()
    drums("generate", "--preset", "lofi-sleepy", "--seed", "8", "--out", out)

    assert (here / "beats" / "lofi-sleepy-8.mid").read_bytes() == played("lofi-sleepy", 8)
    assert capsys.readouterr().out.startswith(f"Wrote {Path('beats', 'lofi-sleepy-8.mid')}\n")


@pytest.mark.parametrize(
    ("out", "file"),
    [
        ("beats/", Path("beats", "lofi-sleepy-8.mid")),
        (f"beats{os.sep}", Path("beats", "lofi-sleepy-8.mid")),
        ("beats", Path("beats", "lofi-sleepy-8.mid")),  # not a .mid file, so a folder
        ("bap.mid/", Path("bap.mid", "lofi-sleepy-8.mid")),  # a folder, by its last character
        (f"bap.mid{os.sep}", Path("bap.mid", "lofi-sleepy-8.mid")),
        ("beats/bap", Path("beats", "bap", "lofi-sleepy-8.mid")),
        ("beats/bap.mid", Path("beats", "bap.mid")),
        ("beats/bap.MIDI", Path("beats", "bap.MIDI")),
    ],
)
def test_generate_makes_a_folder_that_is_not_there(
    here: Path, capsys: pytest.CaptureFixture[str], out: str, file: Path
) -> None:
    assert drums("generate", "--preset", "lofi-sleepy", "--seed", "8", "--out", out) == 0

    assert (here / file).read_bytes() == played("lofi-sleepy", 8)
    assert capsys.readouterr().out.startswith(f"Wrote {file}\n")
    assert [path for path in here.rglob("*") if path.is_file()] == [here / file]


def test_split_goes_into_a_folder_made_for_it(here: Path) -> None:
    drums("generate", "--preset", "lofi-rim", "--seed", "12", "--split", "--out", "parts/")

    assert sorted(path.name for path in (here / "parts").iterdir()) == [
        f"lofi-rim-12-{part}.mid" for part in ("hats", "kick", "rim")
    ]


def test_generate_reports_a_folder_it_cannot_make(
    here: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (here / "file.txt").write_bytes(b"")

    assert drums("generate", "--style", "drill", "--out", "file.txt/beat.mid") == 1
    assert capsys.readouterr().err.startswith("musictools: error: cannot make folder file.txt: ")
    assert [path.name for path in here.iterdir()] == ["file.txt"]


def test_generate_reports_a_file_it_cannot_write(
    here: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(*_: object, **__: object) -> None:
        raise PermissionError(errno.EACCES, "Permission denied")

    monkeypatch.setattr(Path, "open", refuse)

    assert drums("generate", "--style", "drill", "--out", "beat.mid") == 1
    assert capsys.readouterr().err == (
        "musictools: error: cannot write beat.mid: Permission denied\n"
    )


# Generating a file per drum


def test_split_writes_a_file_per_drum_with_the_hats_together(here: Path) -> None:
    drums("generate", "--preset", "trap-open-hat", "--seed", "6", "--out", "whole.mid")
    drums("generate", "--preset", "trap-open-hat", "--seed", "6", "--out", "t.mid", "--split")
    parts = {path.stem: notes_in(path) for path in here.glob("t-*.mid")}
    pitch = {name: GENERAL_MIDI[Instrument.named(name)] for name in ("kick", "snare", "clap")}

    assert set(parts) == {"t-kick", "t-snare", "t-clap", "t-hats"}
    for name, note in pitch.items():
        assert {n[1] for n in parts[f"t-{name}"]} == {note}
    assert {n[1] for n in parts["t-hats"]} == {42, 46}
    assert sorted(n for notes in parts.values() for n in notes) == sorted(
        notes_in(here / "whole.mid")
    )
    assert {length_of(path) for path in here.glob("t-*.mid")} == {16 * TICKS_PER_BEAT}
    assert {mido.MidiFile(p).tracks[0].name for p in here.glob("t-*.mid")} == {
        f"trap-open-hat-6 {part}" for part in ("kick", "snare", "clap", "hats")
    }


def test_split_names_files_after_the_preset_and_seed(
    here: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    drums("generate", "--preset", "lofi-rim", "--seed", "12", "--split")

    assert capsys.readouterr().out.splitlines()[:-1] == [
        f"Wrote lofi-rim-12-{part}.mid" for part in ("kick", "rim", "hats")
    ]


def test_split_writes_nothing_if_any_file_is_there(
    here: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (here / "t-snare.mid").write_bytes(b"keep")
    (here / "t-hats.mid").write_bytes(b"keep")
    argv = ["generate", "--preset", "trap-open-hat", "--out", "t.mid", "--split"]

    assert drums(*argv) == 1
    assert capsys.readouterr().err == (
        "musictools: error: t-snare.mid, t-hats.mid already exist; pass --force to replace them\n"
    )
    assert sorted(path.name for path in here.iterdir()) == ["t-hats.mid", "t-snare.mid"]


def test_split_leaves_out_silent_drums() -> None:
    tracks = {
        Instrument.KICK: [Hit(0)],
        Instrument.CRASH: [],
        Instrument.OPEN_HAT: [Hit(1)],
        Instrument.CLOSED_HAT: [Hit(0)],
    }
    pattern = DrumPattern(1, tracks)

    assert _split(pattern) == {
        "kick": [Instrument.KICK],
        "hats": [Instrument.OPEN_HAT, Instrument.CLOSED_HAT],
    }
