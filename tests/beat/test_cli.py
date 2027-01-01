import shlex
from pathlib import Path

import mido
import pytest

from musictools.cli import main
from musictools.drums import GENERAL_MIDI, PRESETS, Instrument, Preset, Style, pick_preset
from musictools.melody import MELODY_STYLES
from musictools.midi import TICKS_PER_BEAT
from musictools.theory import Key

PARTS = ("drums.mid", "808.mid", "melody.mid")
TRAP_7 = "trap-sixteenth-hats-7-F#-phrygian"


def beat(*argv: str) -> int:
    return main(["beat", "generate", *argv])


def usage_error(capsys: pytest.CaptureFixture[str], *argv: str) -> str:
    """Run a command that argparse refuses, and return what it printed."""
    with pytest.raises(SystemExit) as exit_:
        beat(*argv)
    assert exit_.value.code == 2
    return capsys.readouterr().err


def track(path: Path) -> mido.MidiTrack:
    (only,) = mido.MidiFile(path).tracks
    return only


def notes(path: Path) -> list[tuple[int, int]]:
    """Every note in a file, as (the tick it starts on, its pitch)."""
    tick, found = 0, []
    for message in track(path):
        tick += message.time
        if message.type == "note_on" and message.velocity:
            found.append((tick, message.note))
    return found


def tempo_of(path: Path) -> int:
    (tempo,) = [message.tempo for message in track(path) if message.type == "set_tempo"]
    return int(tempo)


def written(here: Path) -> list[str]:
    return sorted(path.relative_to(here).as_posix() for path in here.rglob("*") if path.is_file())


def only_folder(parent: Path) -> Path:
    (folder,) = parent.iterdir()
    return folder


@pytest.fixture
def here(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.chdir(tmp_path)
    return tmp_path


def remade(here: Path, output: str) -> list[bytes]:
    """The files that the three commands a beat ends with write: drums, 808 and melody."""
    files = []
    for number, line in enumerate(output.splitlines()[-3:]):
        program, *argv = shlex.split(line)
        assert program == "musictools"
        assert main([*argv, "--out", f"again/{number}/"]) == 0
        (file,) = (here / "again" / str(number)).iterdir()
        files.append(file.read_bytes())
    return files


# What it writes


def test_generate_writes_three_parts_in_a_folder(
    here: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert beat("--key", "F#", "--style", "trap", "--seed", "7") == 0

    folder = Path(TRAP_7)
    advice = (
        "One command for each part. "
        "For another melody, change its --seed; for another 808, add --take 2:"
    )
    assert written(here) == sorted(f"{TRAP_7}/{part}" for part in PARTS)
    assert capsys.readouterr().out.splitlines() == [
        f"Wrote {folder / 'drums.mid'}",
        f"Wrote {folder / '808.mid'}",
        f"Wrote {folder / 'melody.mid'}",
        "trap-sixteenth-hats beat in F# phrygian: 4 bars at 145 BPM, seed 7",
        advice,
        "  musictools drums generate --preset trap-sixteenth-hats --seed 7",
        '  musictools bass generate --key "F# phrygian" --preset trap-sixteenth-hats --seed 7',
        '  musictools melody generate --key "F# phrygian" --style trap --seed 7',
    ]


@pytest.mark.parametrize("options", [[], ["--bars", "8", "--chords", "i VI III VII"]])
@pytest.mark.parametrize("preset", PRESETS, ids=lambda preset: preset.name)
def test_each_part_is_the_file_its_own_command_writes(
    here: Path, capsys: pytest.CaptureFixture[str], preset: Preset, options: list[str]
) -> None:
    assert beat("--key", "C minor", "--preset", preset.name, "--seed", "3", *options) == 0

    parts = [(here / f"{preset.name}-3-C-minor" / part).read_bytes() for part in PARTS]
    assert remade(here, capsys.readouterr().out) == parts


@pytest.mark.parametrize("style", list(Style))
def test_the_parts_share_a_key_a_tempo_and_a_length(here: Path, style: Style) -> None:
    for seed in range(6):
        beat("--key", "Bb", "--style", style.value, "--seed", str(seed), "--out", f"{seed}/")
        folder = only_folder(here / str(seed))
        drums, bass, melody = (folder / part for part in PARTS)
        keys = {f"Bb-{'-'.join(s.name.split())}": Key("Bb", s) for s in MELODY_STYLES[style].scales}
        key = keys[folder.name.removeprefix(f"{pick_preset(style, seed).name}-{seed}-")]

        assert all(pitch in key for _, pitch in [*notes(bass), *notes(melody)])
        assert tempo_of(drums) == tempo_of(bass) == tempo_of(melody)
        for part in (drums, bass, melody):
            assert sum(message.time for message in track(part)) == 16 * TICKS_PER_BEAT
        kicks = {tick for tick, pitch in notes(drums) if pitch == GENERAL_MIDI[Instrument.KICK]}
        assert {tick for tick, _ in notes(bass)} <= kicks


def test_a_style_lets_the_seed_pick_the_preset_as_drums_does(here: Path) -> None:
    for seed in range(4):
        beat("--key", "F# minor", "--style", "lofi", "--seed", str(seed))

    assert {path.name for path in here.iterdir()} == {
        f"{pick_preset(Style.LOFI, seed).name}-{seed}-F#-minor" for seed in range(4)
    }


def test_the_same_seed_and_options_make_the_same_beat(here: Path) -> None:
    for out in ("one/", "two/"):
        beat("--key", "D", "--style", "drill", "--seed", "11", "--out", out)
    first, second = (only_folder(here / out) for out in ("one", "two"))

    assert first.name == second.name
    for part in PARTS:
        assert (first / part).read_bytes() == (second / part).read_bytes()


def test_generate_without_a_seed_prints_one_that_makes_it_again(
    here: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    beat("--key", "Eb", "--style", "west-coast", "--out", "first/")
    (summary,) = [line for line in capsys.readouterr().out.splitlines() if "(pass --seed" in line]
    seed = summary.split("(pass --seed ")[1].removesuffix(
        " with the same options to make it again)"
    )
    beat("--key", "Eb", "--style", "west-coast", "--out", "second/", "--seed", seed)
    first, second = (only_folder(here / out) for out in ("first", "second"))

    assert first.name == second.name
    assert [(first / p).read_bytes() for p in PARTS] == [(second / p).read_bytes() for p in PARTS]


# Options


def test_chords_go_to_the_808_and_the_melody(
    here: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    beat("--key", "F# minor", "--style", "trap", "--seed", "7", "--chords", " i  VI | III VII ")
    out = capsys.readouterr().out
    folder = only_folder(here)

    assert "trap-sixteenth-hats beat in F# minor over F#m D A E: 4 bars at 145 BPM, seed 7" in out
    *_, drums, bass, melody = out.splitlines()
    assert "--chords" not in drums
    assert bass.endswith('--chords "i VI | III VII"')
    assert melody.endswith('--chords "i VI | III VII"')
    bar = 4 * TICKS_PER_BEAT
    first = {tick // bar: pitch for tick, pitch in reversed(notes(folder / "808.mid"))}
    assert [first[number] % 12 for number in range(4)] == [6, 2, 9, 4]  # F#, D, A, E
    assert remade(here, out) == [(folder / part).read_bytes() for part in PARTS]


def test_chords_over_a_tonic_are_read_in_the_scale_the_seed_picks(
    here: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    beat("--key", "F#", "--style", "trap", "--seed", "7", "--chords", "i bII")

    assert "in F# phrygian over F#m G:" in capsys.readouterr().out
    assert [path.name for path in here.iterdir()] == [TRAP_7]


@pytest.mark.parametrize("bpm", ["72", "142.37", "98.7654321"])
def test_bpm_is_stored_in_every_part(
    here: Path, capsys: pytest.CaptureFixture[str], bpm: str
) -> None:
    argv = ["--key", "A minor", "--preset", "crunk-snare-roll", "--seed", "2", "--bars", "8"]
    beat(*argv, "--bpm", bpm)
    out = capsys.readouterr().out
    parts = [here / "crunk-snare-roll-2-A-minor" / part for part in PARTS]

    assert f": 8 bars at {float(bpm):g} BPM, seed 2" in out
    assert {tempo_of(part) for part in parts} == {round(60_000_000 / float(bpm))}
    assert all(f"--bpm {bpm}" in line for line in out.splitlines()[-3:])
    assert remade(here, out) == [part.read_bytes() for part in parts]


def test_a_drum_map_goes_to_the_drums(here: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (here / "my maps").mkdir()
    kit = Path("my maps", "kit.toml")
    drums = ["kick", "snare", "clap", "rim", "hat", "open-hat", "cowbell", "perc", "crash"]
    kit.write_text(
        "".join(f"{drum} = {60 + i}\n" for i, drum in enumerate(drums)), encoding="utf-8"
    )
    argv = ["--key", "C", "--preset", "memphis-cowbell-riff", "--seed", "1"]

    beat(*argv, "--out", "mapped/", "--drum-map", str(kit))
    mapped = capsys.readouterr().out
    beat(*argv, "--out", "plain/")
    plain = capsys.readouterr().out
    first, second = (only_folder(here / out) for out in ("mapped", "plain"))

    assert min(pitch for _, pitch in notes(first / "drums.mid")) == 60
    assert (first / "808.mid").read_bytes() == (second / "808.mid").read_bytes()
    assert (first / "melody.mid").read_bytes() == (second / "melody.mid").read_bytes()
    assert mapped.count("--drum-map") == 1
    assert "past the 16 pads" in plain
    assert "past the 16 pads" not in mapped
    assert remade(here, mapped) == [(first / part).read_bytes() for part in PARTS]


# Where files go


@pytest.mark.parametrize("out", ["beats", "beats/", "a/b"])
def test_out_names_the_folder_the_beats_folder_goes_in(here: Path, out: str) -> None:
    for seed in ("7", "8"):
        assert beat("--key", "F# phrygian", "--style", "trap", "--seed", seed, "--out", out) == 0

    other = f"{pick_preset(Style.TRAP, 8).name}-8-F#-phrygian"
    assert {path.name for path in (here / out).iterdir()} == {TRAP_7, other}


def test_out_cannot_name_a_file(here: Path, capsys: pytest.CaptureFixture[str]) -> None:
    error = usage_error(capsys, "--key", "F#", "--style", "trap", "--out", "bap.mid")

    assert "argument --out: a beat is three files, so name a folder, not bap.mid" in error
    assert written(here) == []


def test_a_folder_named_like_a_file_is_still_a_folder(here: Path) -> None:
    (here / "old.mid").mkdir()

    assert beat("--key", "F#", "--style", "trap", "--seed", "7", "--out", "old.mid") == 0
    assert only_folder(here / "old.mid").name == TRAP_7


@pytest.mark.parametrize("part", PARTS)
def test_nothing_is_written_if_any_part_is_there(
    here: Path, capsys: pytest.CaptureFixture[str], part: str
) -> None:
    argv = ["--key", "F#", "--style", "trap", "--seed", "7"]
    (here / TRAP_7).mkdir()
    (here / TRAP_7 / part).write_bytes(b"mine")

    assert beat(*argv) == 1
    taken = Path(TRAP_7, part)
    assert capsys.readouterr().err == (
        f"musictools: error: {taken} already exists; pass --force to replace it\n"
    )
    assert written(here) == [f"{TRAP_7}/{part}"]
    assert taken.read_bytes() == b"mine"

    assert beat(*argv, "--force") == 0
    assert taken.read_bytes().startswith(b"MThd")
    assert len(written(here)) == 3


@pytest.mark.parametrize("part", PARTS)
def test_force_replaces_no_part_if_one_cannot_be(
    here: Path, capsys: pytest.CaptureFixture[str], part: str
) -> None:
    others = [other for other in PARTS if other != part]
    (here / TRAP_7 / part).mkdir(parents=True)  # a folder, which no file can replace
    for other in others:
        (here / TRAP_7 / other).write_bytes(b"old")

    assert beat("--key", "F#", "--style", "trap", "--seed", "7", "--force") == 1

    (error,) = capsys.readouterr().err.splitlines()
    assert error.startswith(f"musictools: error: cannot write {Path(TRAP_7, part)}: ")
    assert written(here) == sorted(f"{TRAP_7}/{other}" for other in others)
    assert {(here / TRAP_7 / other).read_bytes() for other in others} == {b"old"}


# What it refuses


@pytest.mark.parametrize(
    ("argv", "message"),
    [
        (["--style", "trap"], "the following arguments are required: --key"),
        (["--key", "F#"], "one of the arguments --style --preset is required"),
        (["--key", "F#", "--style", "trap", "--preset", "lofi-rim"], "not allowed with argument"),
        (["--key", "H", "--style", "trap"], "argument --key: "),
        (["--key", "F#", "--style", "trap", "--bars", "6"], "must be 4 or 8, not 6"),
        (["--key", "F#", "--style", "trap", "--bpm", "5"], "must be from 20 to 999, not 5"),
        (["--key", "F#", "--style", "trap", "--chords", "i Q"], "argument --chords: "),
        (["--key", "F#", "--style", "trap", "--seed", "-1"], "must be 0 or more, not -1"),
    ],
)
def test_generate_refuses_a_bad_value(
    here: Path, capsys: pytest.CaptureFixture[str], argv: list[str], message: str
) -> None:
    assert message in usage_error(capsys, *argv)
    assert written(here) == []


@pytest.mark.parametrize(
    ("options", "message"),
    [
        (["--chords", "i VI III VII i"], "chords"),
        (["--drum-map", "none.toml"], "cannot read drum map none.toml"),
        (["--drum-map", "kick.toml"], "the drum map has no note for"),
    ],
)
def test_a_problem_with_one_part_writes_none(
    here: Path, capsys: pytest.CaptureFixture[str], options: list[str], message: str
) -> None:
    (here / "kick.toml").write_text("kick = 36\n", encoding="utf-8")

    assert beat("--key", "F# minor", "--style", "trap", "--seed", "7", *options) == 1
    error = capsys.readouterr().err
    assert error.startswith("musictools: error: ")
    assert message in error
    assert written(here) == ["kick.toml"]
