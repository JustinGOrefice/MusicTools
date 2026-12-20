from dataclasses import replace
from pathlib import Path

import mido
import pytest

from musictools.bass import BASS_STYLES, BassSettings, generate_bass
from musictools.cli import main
from musictools.drums import GENERAL_MIDI, Instrument, Style, get_preset, pick_preset, play_preset
from musictools.midi import TICKS_PER_BEAT, Clip, midi_bytes
from musictools.theory import Key

F_SHARP_MINOR = Key.parse("F# minor")
TRAP_7 = "trap-sparse-kick-7-808-F#-minor-take-1"


def bass(*argv: str) -> int:
    return main(["bass", *argv])


def usage_error(capsys: pytest.CaptureFixture[str], *argv: str) -> str:
    """Run a command that argparse refuses, and return what it printed."""
    with pytest.raises(SystemExit) as exit_:
        bass(*argv)
    assert exit_.value.code == 2
    return capsys.readouterr().err


def made(  # noqa: PLR0913  (each mirrors a command-line option)
    preset: str,
    seed: int,
    key: Key,
    name: str,
    *,
    take: int = 1,
    bars: int = 4,
    swing: int | None = None,
    rolls: float | None = None,
    settings: BassSettings | None = None,
    chords: str | None = None,
    tempo: float | None = None,
) -> bytes:
    """The file `generate` should write for these options."""
    played = get_preset(preset)
    drums = play_preset(played, seed, bars, swing=swing, rolls=rolls)
    settings = settings or BASS_STYLES[played.style]
    line = generate_bass(drums, key, seed, take=take, settings=settings, chords=chords)
    tempo = played.default_tempo if tempo is None else tempo
    clip = line.clip
    return midi_bytes(Clip(clip.notes, clip.length, name=name, tempo=tempo, time_signature=(4, 4)))


def track(path: Path) -> mido.MidiTrack:
    (only,) = mido.MidiFile(path).tracks
    return only


def starts(path: Path, note: int | None = None) -> set[int]:
    """The ticks notes start on, of one note if given."""
    ticks, found = 0, set()
    for message in track(path):
        ticks += message.time
        if message.type == "note_on" and message.velocity and note in {None, message.note}:
            found.add(ticks)
    return found


def tempo_of(path: Path) -> int:
    (tempo,) = [message.tempo for message in track(path) if message.type == "set_tempo"]
    return int(tempo)


def written(here: Path) -> list[str]:
    return sorted(str(path.relative_to(here)) for path in here.rglob("*") if path.is_file())


@pytest.fixture
def here(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.chdir(tmp_path)
    return tmp_path


# Generating


def test_generate_over_a_preset(here: Path, capsys: pytest.CaptureFixture[str]) -> None:
    argv = ["generate", "--key", "F# minor", "--preset", "trap-sparse-kick", "--seed", "7"]

    assert bass(*argv) == 0
    file = here / f"{TRAP_7}.mid"
    assert file.read_bytes() == made("trap-sparse-kick", 7, F_SHARP_MINOR, TRAP_7)
    assert capsys.readouterr().out.splitlines() == [
        f"Wrote {TRAP_7}.mid: F# minor, take 1",
        "808 line over trap-sparse-kick, seed 7: 4 bars at 145 BPM",
        "Drums to match: musictools drums generate --preset trap-sparse-kick --seed 7",
    ]
    assert track(file).name == TRAP_7
    assert sum(message.time for message in track(file)) == 16 * TICKS_PER_BEAT


@pytest.mark.parametrize(
    "options",
    [
        ["--preset", "trap-sparse-kick", "--seed", "7"],
        ["--style", "boom-bap", "--seed", "12", "--bars", "8"],
        ["--style", "lofi", "--seed", "3", "--swing", "66", "--rolls", "0.5"],
        ["--preset", "drill-ghost-snare", "--seed", "40", "--bars", "3", "--rolls", "1"],
        # rolls rounded in the 7th digit would loosen the kicks differently
        ["--preset", "lofi-rim", "--seed", "0", "--rolls", "0.6118971"],
        ["--preset", "boom-bap-ghost-snare", "--seed", "5", "--rolls", "0.1234567891234"],
    ],
)
def test_every_note_starts_on_a_kick_of_the_drums_it_names(
    here: Path, capsys: pytest.CaptureFixture[str], options: list[str]
) -> None:
    bass("generate", "--key", "C minor", *options, "--density", "1", "--out", "bass/")
    *_, drums_line = capsys.readouterr().out.splitlines()
    drums_command = drums_line.removeprefix("Drums to match: ").split()

    assert drums_command[:3] == ["musictools", "drums", "generate"]
    assert main([*drums_command[1:], "--out", "drums/"]) == 0
    (bass_file,) = (here / "bass").iterdir()
    (drums_file,) = (here / "drums").iterdir()
    assert starts(bass_file) == starts(drums_file, GENERAL_MIDI[Instrument.KICK])  # each kick


def test_a_style_lets_the_seed_pick_the_preset_as_drums_does(here: Path) -> None:
    for seed in range(8):
        bass("generate", "--key", "F# minor", "--style", "trap", "--seed", str(seed))
    picked = {pick_preset(Style.TRAP, seed).name for seed in range(8)}

    assert {name.rsplit("-", 6)[0] for name in written(here)} == picked
    assert len(picked) == 3


def test_generate_without_a_seed_prints_one_that_makes_it_again(
    here: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    bass("generate", "--key", "Eb dorian", "--preset", "lofi-rim")
    _, summary, drums_line = capsys.readouterr().out.splitlines()
    seed = int(drums_line.rsplit(" ", 1)[1])

    assert summary.endswith(f"(pass --seed {seed} with the same options to make it again)")
    (file,) = here.iterdir()
    assert file.read_bytes() == made("lofi-rim", seed, Key.parse("Eb dorian"), file.stem)


def test_count_makes_takes_over_the_same_drums(
    here: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    argv = ["generate", "--key", "F# minor", "--preset", "trap-sparse-kick", "--seed", "7"]

    assert bass(*argv, "--count", "3") == 0
    names = [f"trap-sparse-kick-7-808-F#-minor-take-{take}" for take in (1, 2, 3)]
    assert written(here) == [f"{name}.mid" for name in names]
    assert capsys.readouterr().out.splitlines() == [
        *(f"Wrote {name}.mid: F# minor, take {take}" for take, name in enumerate(names, 1)),
        "3 808 lines over trap-sparse-kick, seed 7: 4 bars each at 145 BPM",
        "Drums to match: musictools drums generate --preset trap-sparse-kick --seed 7",
    ]
    for take, name in enumerate(names, 1):
        assert (here / f"{name}.mid").read_bytes() == made(
            "trap-sparse-kick", 7, F_SHARP_MINOR, name, take=take
        )
    assert len({(here / f"{name}.mid").read_bytes() for name in names}) == 3


def test_take_makes_one_take_again(here: Path) -> None:
    argv = ["generate", "--key", "F# minor", "--preset", "drill-open-hat", "--seed", "2"]
    bass(*argv, "--count", "3", "--out", "all/")
    bass(*argv, "--take", "2", "--out", "one/")
    name = "drill-open-hat-2-808-F#-minor-take-2.mid"

    assert written(here / "one") == [name]
    assert (here / "one" / name).read_bytes() == (here / "all" / name).read_bytes()


def test_a_named_file_is_numbered_for_several_takes(here: Path) -> None:
    argv = ["generate", "--key", "A minor", "--preset", "boom-bap-classic", "--seed", "1"]
    bass(*argv, "--count", "2", "--take", "4", "--out", "808.mid")

    assert written(here) == ["808-1.mid", "808-2.mid"]
    assert track(here / "808-2.mid").name == "boom-bap-classic-1-808-A-minor-take-5"


def test_generate_over_chords(here: Path, capsys: pytest.CaptureFixture[str]) -> None:
    argv = ["generate", "--key", "F# minor", "--preset", "trap-sparse-kick", "--seed", "7"]

    assert bass(*argv, "--chords", "i VI III VII") == 0
    file = here / f"{TRAP_7}.mid"
    assert file.read_bytes() == made(
        "trap-sparse-kick", 7, F_SHARP_MINOR, TRAP_7, chords="F#m D A E"
    )
    assert capsys.readouterr().out.splitlines()[0] == (
        f"Wrote {TRAP_7}.mid: F# minor over F#m D A E, take 1"
    )


def test_octave_and_density_replace_the_styles(here: Path) -> None:
    argv = ["generate", "--key", "G minor", "--preset", "drill-rim-snare", "--seed", "5"]
    bass(*argv, "--octave", "1", "--density", "0.5")
    name = "drill-rim-snare-5-808-G-minor-take-1"
    settings = replace(BASS_STYLES[Style.DRILL], octave=1, density=0.5)

    assert (here / f"{name}.mid").read_bytes() == made(
        "drill-rim-snare", 5, Key.parse("G minor"), name, settings=settings
    )


def test_the_drums_options_are_passed_on_to_the_drums_command(
    here: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    argv = ["generate", "--key", "C minor", "--preset", "lofi-dusty", "--seed", "9"]
    bass(*argv, "--bars", "8", "--swing", "60", "--rolls", "0.25", "--bpm", "75")
    name = "lofi-dusty-9-808-C-minor-take-1"

    assert (here / f"{name}.mid").read_bytes() == made(
        "lofi-dusty", 9, Key.parse("C minor"), name, bars=8, swing=60, rolls=0.25, tempo=75
    )
    _, summary, drums_line = capsys.readouterr().out.splitlines()
    assert summary == "808 line over lofi-dusty, seed 9: 8 bars at 75 BPM"
    assert drums_line.removeprefix("Drums to match: ").split() == [
        "musictools", "drums", "generate", "--preset", "lofi-dusty", "--seed", "9",
        "--bars", "8", "--bpm", "75", "--swing", "60", "--rolls", "0.25",
    ]  # fmt: skip


def test_the_drums_command_makes_drums_at_the_basss_tempo(
    here: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    argv = ["generate", "--key", "F# minor", "--preset", "trap-open-hat", "--seed", "3"]
    bass(*argv, "--bpm", "92.5", "--out", "bass.mid")
    drums_command = capsys.readouterr().out.splitlines()[-1].removeprefix("Drums to match: ")
    main([*drums_command.split()[1:], "--out", "drums.mid"])

    assert "--bpm 92.5" in drums_command
    assert tempo_of(here / "drums.mid") == tempo_of(here / "bass.mid") == round(60_000_000 / 92.5)


def test_generate_does_not_replace_a_file_without_force(
    here: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    argv = ["generate", "--key", "F# minor", "--preset", "trap-sparse-kick", "--seed", "7"]
    (here / f"{TRAP_7}.mid").write_bytes(b"mine")

    assert bass(*argv) == 1
    assert capsys.readouterr().err == (
        f"musictools: error: {TRAP_7}.mid already exists; pass --force to replace it\n"
    )
    assert (here / f"{TRAP_7}.mid").read_bytes() == b"mine"
    assert bass(*argv, "--force") == 0
    assert (here / f"{TRAP_7}.mid").read_bytes() != b"mine"


# Bad input


@pytest.mark.parametrize(
    ("option", "value", "message"),
    [
        ("--key", "F#", "give a scale after the tonic in 'F#'"),
        ("--key", "H minor", "unknown tonic 'H'"),
        ("--preset", "trap", "unknown preset 'trap'; choose one of: boom-bap-classic"),
        ("--seed", "-1", "must be 0 or more, not -1"),
        ("--bars", "0", "must be from 1 to 256, not 0"),
        ("--swing", "49", "must be from 50 to 75, not 49"),
        ("--rolls", "2", "must be from 0 to 1, not 2"),
        ("--chords", "i Q", "'Q' is not a chord name"),
        ("--bpm", "10", "must be from 20 to 999, not 10"),
        ("--octave", "-2", "must be from -1 to 6, not -2"),
        ("--octave", "7", "must be from -1 to 6, not 7"),
        ("--density", "0", "must be more than 0 and at most 1, not 0"),
        ("--density", "1.5", "must be from 0 to 1, not 1.5"),
        ("--take", "0", "must be 1 or more, not 0"),
        ("--count", "101", "must be from 1 to 100, not 101"),
    ],
)
def test_generate_refuses_a_bad_value(
    here: Path, capsys: pytest.CaptureFixture[str], option: str, value: str, message: str
) -> None:
    others = {"--key": "C minor", "--preset": "trap-sparse-kick"}
    others.pop(option, None)
    argv = [word for pair in others.items() for word in pair]
    error = usage_error(capsys, "generate", *argv, option, value)

    assert f"argument {option}: {message}" in error
    assert not written(here)


def test_generate_needs_drums_to_follow(here: Path, capsys: pytest.CaptureFixture[str]) -> None:
    error = usage_error(capsys, "generate", "--key", "C minor")

    assert "one of the arguments --style --preset is required" in error


def test_generate_takes_a_style_or_a_preset_not_both(
    here: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    argv = ["generate", "--key", "C minor", "--style", "trap", "--preset", "trap-open-hat"]

    assert "not allowed with argument --style" in usage_error(capsys, *argv)


@pytest.mark.parametrize(
    ("key", "chords", "message"),
    [
        ("F# minor", "i VI III VII iv", "5 chords do not fit in 4 bars, at one chord a bar"),
        ("F# minor pentatonic", "i Bb",
         "Bb has none of the notes of F# minor pentatonic to play over it"),
    ],
)  # fmt: skip
def test_chords_that_do_not_fit_are_reported(
    here: Path, capsys: pytest.CaptureFixture[str], key: str, chords: str, message: str
) -> None:
    argv = ["generate", "--key", key, "--style", "trap", "--chords", chords, "--count", "2"]

    assert bass(*argv) == 1
    assert capsys.readouterr().err == f"musictools: error: {message}\n"
    assert not written(here)


def test_bass_needs_a_command(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exit_:
        bass()
    assert exit_.value.code == 2
    assert "the following arguments are required: COMMAND" in capsys.readouterr().err
