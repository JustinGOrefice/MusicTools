import os
import re
from dataclasses import replace
from pathlib import Path

import mido
import pytest

from musictools.cli import main
from musictools.drums import Style, presets_for
from musictools.melody import MELODY_STYLES, Form, MotifSettings, generate_melody
from musictools.midi import TICKS_PER_BEAT, Clip, midi_bytes
from musictools.theory import SCALES, Key

STYLE_NAMES = (
    "boom-bap, trap, drill, lofi, west-coast, crunk, memphis, bounce, electro, jersey-club"
)
"""The styles melodies come in, as `--style` lists them."""


def melody(*argv: str) -> int:
    return main(["melody", *argv])


def usage_error(capsys: pytest.CaptureFixture[str], *argv: str) -> str:
    """Run a command that argparse refuses, and return what it printed."""
    with pytest.raises(SystemExit) as exit_:
        melody(*argv)
    assert exit_.value.code == 2
    return capsys.readouterr().err


def made(  # noqa: PLR0913  (each mirrors a command-line option)
    style: Style | None,
    key: Key | str,
    seed: int,
    name: str,
    *,
    bars: int = 4,
    tempo: float | None = None,
    settings: MotifSettings | None = None,
    chords: str | None = None,
) -> bytes:
    """The file `generate` should write for these options."""
    clip = generate_melody(style, key, seed, bars=bars, settings=settings, chords=chords).clip
    if tempo is None:
        tempo = 90 if style is None else presets_for(style)[0].default_tempo
    return midi_bytes(Clip(clip.notes, clip.length, name=name, tempo=tempo, time_signature=(4, 4)))


def track(path: Path) -> mido.MidiTrack:
    (only,) = mido.MidiFile(path).tracks
    return only


def tempo_of(path: Path) -> int:
    (tempo,) = [m.tempo for m in track(path) if m.type == "set_tempo"]
    return int(tempo)


def written(here: Path) -> list[str]:
    return sorted(str(path.relative_to(here)) for path in here.rglob("*") if path.is_file())


@pytest.fixture
def here(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.chdir(tmp_path)
    return tmp_path


# Listing scales


def test_scales_lists_every_scale_with_its_notes_and_styles(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert melody("scales") == 0
    header, *rows = capsys.readouterr().out.splitlines()

    assert header.split() == ["SCALE", "IN", "C", "STYLES"]
    assert [row[: len(scale.name) + 2] for row, scale in zip(rows, SCALES, strict=True)] == [
        f"{scale.name}  " for scale in SCALES
    ]
    assert rows[1].split() == ["minor", "C", "D", "Eb", "F", "G", "Ab", "Bb", "drill,", "crunk,",
                               "memphis,", "bounce,", "electro,", "jersey-club"]  # fmt: skip
    assert rows[2].split() == ["harmonic", "minor", "C", "D", "Eb", "F", "G", "Ab", "B",
                               "trap,", "drill,", "crunk"]  # fmt: skip
    assert rows[4].split() == ["phrygian", "C", "Db", "Eb", "F", "G", "Ab", "Bb",
                               "trap,", "memphis,", "electro"]  # fmt: skip
    assert rows[6].split() == ["major", "pentatonic", "C", "D", "E", "G", "A"]  # no style's
    assert len({row.index("C ") for row in rows}) == 1  # the notes line up


def test_scales_names_every_style_that_chooses_each(capsys: pytest.CaptureFixture[str]) -> None:
    melody("scales")
    header, *rows = capsys.readouterr().out.splitlines()
    column = header.index("STYLES")
    listed = {scale: set(row[column:].split(", ")) for scale, row in zip(SCALES, rows, strict=True)}

    for style in MELODY_STYLES:
        for scale in MELODY_STYLES[style].scales:
            assert style.value in listed[scale]


# Generating


def test_generate_in_a_style(here: Path, capsys: pytest.CaptureFixture[str]) -> None:
    argv = ["generate", "--key", "F# minor", "--style", "trap", "--seed", "7"]

    assert melody(*argv) == 0
    file = here / "F#-minor-trap-7.mid"
    form = generate_melody(Style.TRAP, Key.parse("F# minor"), 7).form
    assert file.read_bytes() == made(Style.TRAP, Key.parse("F# minor"), 7, "F#-minor-trap-7")
    assert capsys.readouterr().out.splitlines() == [
        f"Wrote F#-minor-trap-7.mid: F# minor, form {form}, seed 7",
        "trap melody: 4 bars at 145 BPM",
    ]
    assert track(file).name == "F#-minor-trap-7"
    assert sum(message.time for message in track(file)) == 16 * TICKS_PER_BEAT


@pytest.mark.parametrize("style", list(MELODY_STYLES))
def test_a_style_plays_at_its_drums_tempo(here: Path, style: Style) -> None:
    melody("generate", "--key", "A minor", "--style", style.value, "--seed", "1")
    tempos = {preset.default_tempo for preset in presets_for(style)}

    assert len(tempos) == 1
    (tempo,) = tempos
    assert tempo_of(here / f"A-minor-{style.value}-1.mid") == round(60_000_000 / tempo)


def test_generate_without_a_style_is_plain(here: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert melody("generate", "--key", "C phrygian", "--seed", "3") == 0
    file = here / "C-phrygian-3.mid"

    assert file.read_bytes() == made(None, Key.parse("C phrygian"), 3, "C-phrygian-3")
    assert tempo_of(file) == round(60_000_000 / 90)
    assert capsys.readouterr().out.splitlines()[1] == "melody: 4 bars at 90 BPM"


def test_a_tonic_lets_the_style_choose_the_scale(here: Path) -> None:
    for seed in range(8):
        melody("generate", "--key", "Bb", "--style", "boom bap", "--seed", str(seed))
    keys = {path.stem.rsplit("-boom-bap-", 1)[0] for path in here.iterdir()}

    assert keys == {"Bb-dorian", "Bb-minor-pentatonic"}


def test_the_name_of_a_file_makes_it_again(here: Path) -> None:
    melody("generate", "--key", "f#", "--style", "drill", "--seed", "11")
    (first,) = here.iterdir()
    key = " ".join(first.stem.split("-")[:-2])

    melody("generate", "--key", key, "--style", "drill", "--seed", "11", "--out", "again.mid")
    assert first.read_bytes() == (here / "again.mid").read_bytes()


def test_generate_without_a_seed_prints_one_that_makes_it_again(
    here: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert melody("generate", "--key", "E dorian", "--style", "lofi") == 0
    out = capsys.readouterr().out
    again = r"seed (\d+) with the same options to make it again\)$"
    seed = re.search(again, out, re.MULTILINE)
    assert seed

    argv = ["--key", "E dorian", "--style", "lofi", "--seed", seed[1], "--out", "again.mid"]
    melody("generate", *argv)
    original = here / f"E-dorian-lofi-{seed[1]}.mid"
    assert original.read_bytes() == (here / "again.mid").read_bytes()


def test_a_chosen_seed_is_short(here: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("secrets.randbelow", lambda limit: limit - 1)
    melody("generate", "--key", "D minor")

    assert written(here) == ["D-minor-9999.mid"]


def test_generate_over_chords(here: Path, capsys: pytest.CaptureFixture[str]) -> None:
    argv = ["generate", "--key", "F# minor", "--style", "trap", "--seed", "7"]

    assert melody(*argv, "--chords", "i VI III VII") == 0
    file = here / "F#-minor-trap-7.mid"
    key = Key.parse("F# minor")
    over = generate_melody(Style.TRAP, key, 7, chords="i VI III VII")
    assert file.read_bytes() == made(Style.TRAP, key, 7, "F#-minor-trap-7", chords="F#m D A E")
    assert file.read_bytes() != made(Style.TRAP, key, 7, "F#-minor-trap-7")
    assert capsys.readouterr().out.splitlines() == [
        f"Wrote F#-minor-trap-7.mid: F# minor over F#m D A E, form {over.form}, seed 7",
        "trap melody: 4 bars at 145 BPM",
    ]


def test_chords_over_a_tonic_are_read_in_the_scale_each_seed_picks(
    here: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    argv = ["generate", "--key", "F#", "--style", "lofi", "--chords", "i, VI, III, VII"]
    melody(*argv, "--count", "12", "--seed", "0")
    lines = capsys.readouterr().out.splitlines()[:-1]

    assert {re.sub(r", form .*", "", line.split(": ", 1)[1]) for line in lines} == {
        "F# dorian over F#m D A E",
        "F# major over F#m D# A# E#",
    }
    for line in lines:
        name = line.split()[1].removesuffix(":")
        seed = int(line.rsplit(" ", 1)[1])
        file = here / name

        assert file.read_bytes() == made(Style.LOFI, "F#", seed, file.stem, chords="i VI III VII")


def test_the_same_chords_make_the_same_melody_again(here: Path) -> None:
    melody("generate", "--key", "C minor", "--chords", "i iv", "--seed", "4", "--out", "a.mid")
    melody("generate", "--key", "C minor", "--chords", "Cm Fm", "--seed", "4", "--out", "b.mid")

    def unnamed(path: Path) -> list[mido.Message]:
        return [message for message in track(path) if message.type != "track_name"]

    assert unnamed(here / "a.mid") == unnamed(here / "b.mid")


def test_generate_8_bars(here: Path, capsys: pytest.CaptureFixture[str]) -> None:
    melody("generate", "--key", "G minor", "--style", "trap", "--bars", "8", "--seed", "2")
    file = here / "G-minor-trap-2.mid"

    assert file.read_bytes() == made(Style.TRAP, Key.parse("G minor"), 2, file.stem, bars=8)
    assert sum(message.time for message in track(file)) == 32 * TICKS_PER_BEAT
    assert "trap melody: 8 bars at 145 BPM" in capsys.readouterr().out


def test_generate_bpm_sets_only_the_tempo(here: Path, capsys: pytest.CaptureFixture[str]) -> None:
    melody("generate", "--key", "C minor", "--style", "lofi", "--seed", "4", "--bpm", "72.5")
    file = here / "C-minor-lofi-4.mid"

    assert file.read_bytes() == made(Style.LOFI, Key.parse("C minor"), 4, file.stem, tempo=72.5)
    assert "at 72.5 BPM" in capsys.readouterr().out


@pytest.mark.parametrize("style", [None, Style.TRAP, Style.JERSEY_CLUB])
def test_octave_and_density_replace_the_styles(here: Path, style: Style | None) -> None:
    chosen = [] if style is None else ["--style", style.value]
    melody("generate", "--key", "A minor", *chosen, "--seed", "5", "--octave", "2",
           "--density", "0.9", "--out", "both.mid")  # fmt: skip
    melody("generate", "--key", "A minor", *chosen, "--seed", "5", "--octave", "5",
           "--out", "octave.mid")  # fmt: skip
    base = MotifSettings() if style is None else MELODY_STYLES[style].motif
    both = replace(base, octave=2, density=0.9)
    name = "-".join(["A-minor", *([] if style is None else [style.value]), "5"])

    assert (here / "both.mid").read_bytes() == made(style, Key.parse("A minor"), 5, name,
                                                    settings=both)  # fmt: skip
    assert (here / "octave.mid").read_bytes() == made(
        style, Key.parse("A minor"), 5, name, settings=replace(base, octave=5)
    )


def test_octave_and_density_keep_crunks_riff(here: Path) -> None:
    melody("generate", "--key", "G minor", "--style", "crunk", "--bars", "8", "--seed", "3",
           "--octave", "4", "--density", "0.3")  # fmt: skip
    riff = replace(MELODY_STYLES[Style.CRUNK].motif, octave=4, density=0.3)
    file = here / "G-minor-crunk-3.mid"

    assert riff.ostinato
    assert file.read_bytes() == made(Style.CRUNK, Key.parse("G minor"), 3, file.stem, bars=8,
                                     settings=riff)  # fmt: skip
    assert file.read_bytes() != made(Style.CRUNK, Key.parse("G minor"), 3, file.stem, bars=8,
                                     settings=replace(riff, ostinato=False))  # fmt: skip


# Generating several


def test_count_makes_one_melody_for_each_seed_from_the_first(
    here: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert melody("generate", "--key", "C phrygian", "--count", "5", "--out", "ideas/",
                  "--seed", "120") == 0  # fmt: skip
    lines = capsys.readouterr().out.splitlines()
    names = [f"C-phrygian-{seed}" for seed in range(120, 125)]

    assert written(here) == [str(Path("ideas", f"{name}.mid")) for name in names]
    for seed, name in zip(range(120, 125), names, strict=True):
        file = here / "ideas" / f"{name}.mid"
        assert file.read_bytes() == made(None, Key.parse("C phrygian"), seed, name)
    assert [line.split(": ")[0] for line in lines[:-1]] == [
        f"Wrote {Path('ideas', name + '.mid')}" for name in names
    ]
    wrote = zip(lines[:-1], range(120, 125), strict=True)
    assert all(line.endswith(f", seed {seed}") for line, seed in wrote)
    assert lines[-1] == "5 melodies: 4 bars each at 90 BPM"


def test_count_with_a_seed_makes_the_same_set_every_time(here: Path) -> None:
    for out in ("one", "two"):
        melody("generate", "--key", "F", "--style", "lofi", "--count", "4", "--seed", "9",
               "--out", out)  # fmt: skip

    assert [p.read_bytes() for p in sorted((here / "one").iterdir())] == [
        p.read_bytes() for p in sorted((here / "two").iterdir())
    ]


def test_count_without_a_seed_prints_the_first(
    here: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    melody("generate", "--key", "D minor", "--style", "drill", "--count", "3")
    out = capsys.readouterr().out
    first = re.search(r"pass --seed (\d+) with the same options to make them again\)$", out)
    assert first
    seeds = [int(seed) for seed in re.findall(r"seed (\d+)$", out, re.MULTILINE)]

    assert seeds == [int(first[1]) + n for n in range(3)]
    assert "3 drill melodies: 4 bars each at 145 BPM" in out


def test_count_numbers_the_files_of_a_named_file(
    here: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    melody("generate", "--key", "Bbm", "--style", "boom-bap", "--count", "3", "--seed", "4",
           "--out", "takes.mid")  # fmt: skip

    assert written(here) == ["takes-1.mid", "takes-2.mid", "takes-3.mid"]
    for number, seed in ((1, 4), (2, 5), (3, 6)):
        name = f"Bb-minor-boom-bap-{seed}"  # the track keeps the name that makes it again
        assert (here / f"takes-{number}.mid").read_bytes() == made(
            Style.BOOM_BAP, Key.parse("Bb minor"), seed, name
        )


# Where files go


@pytest.mark.parametrize(
    ("out", "folder"),
    [
        ("ideas", "ideas"),
        ("ideas/", "ideas"),
        (f"ideas{os.sep}", "ideas"),
        ("ideas/trap", str(Path("ideas", "trap"))),
        ("ideas.v2", "ideas.v2"),
    ],
)
def test_a_folder_is_made_if_it_is_not_there(here: Path, out: str, folder: str) -> None:
    assert melody("generate", "--key", "E minor", "--seed", "1", "--out", out) == 0

    assert written(here) == [str(Path(folder, "E-minor-1.mid"))]


@pytest.mark.parametrize("out", ["beats/melody.mid", "beats/melody.MIDI"])
def test_a_file_is_written_in_a_folder_made_for_it(here: Path, out: str) -> None:
    assert melody("generate", "--key", "E minor", "--seed", "1", "--out", out) == 0

    assert written(here) == [str(Path(out))]


def test_a_folder_named_like_a_file_is_still_a_folder(here: Path) -> None:
    (here / "odd.mid").mkdir()
    melody("generate", "--key", "E minor", "--seed", "1", "--out", "odd.mid")

    assert written(here) == [str(Path("odd.mid", "E-minor-1.mid"))]


def test_generate_does_not_replace_a_file_without_force(
    here: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (here / "melody.mid").write_bytes(b"keep")
    argv = ["generate", "--key", "F# minor", "--style", "trap", "--seed", "1", "--out",
            "melody.mid"]  # fmt: skip

    assert melody(*argv) == 1
    assert capsys.readouterr().err == (
        "musictools: error: melody.mid already exists; pass --force to replace it\n"
    )
    assert (here / "melody.mid").read_bytes() == b"keep"

    assert melody(*argv, "--force") == 0
    assert (here / "melody.mid").read_bytes() == made(
        Style.TRAP, Key.parse("F# minor"), 1, "F#-minor-trap-1"
    )


def test_count_writes_nothing_if_any_file_is_there(
    here: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (here / "ideas").mkdir()
    (here / "ideas" / "C-major-2.mid").write_bytes(b"keep")

    assert melody("generate", "--key", "C major", "--count", "3", "--seed", "1",
                  "--out", "ideas") == 1  # fmt: skip
    taken = Path("ideas", "C-major-2.mid")
    assert capsys.readouterr().err == (
        f"musictools: error: {taken} already exists; pass --force to replace it\n"
    )
    assert written(here) == [str(taken)]


def test_generate_reports_a_folder_it_cannot_make(
    here: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (here / "notes.txt").write_bytes(b"")

    assert melody("generate", "--key", "C major", "--out", "notes.txt/ideas/") == 1
    assert capsys.readouterr().err.startswith(
        f"musictools: error: cannot make folder {Path('notes.txt', 'ideas')}: "
    )
    assert written(here) == ["notes.txt"]


# Bad input


@pytest.mark.parametrize(
    ("option", "value", "message"),
    [
        ("--key", "H minor", "unknown tonic 'H'; choose one of: C, C#, Db"),
        ("--key", "H", "unknown tonic 'H'"),
        ("--key", "C lydian", "unknown scale 'lydian'; choose one of: major, minor"),
        ("--key", "", "'' is not a key like 'F# minor' or 'C phrygian'"),
        (
            "--style",
            "dubstep",
            f"unknown style 'dubstep'; choose one of: {STYLE_NAMES}\n",
        ),
        ("--bars", "5", "must be 4 or 8, not 5"),
        ("--bars", "16", "must be 4 or 8, not 16"),
        ("--bars", "four", "'four' is not a whole number"),
        ("--bpm", "19", "must be from 20 to 999, not 19"),
        ("--bpm", "fast", "'fast' is not a number"),
        ("--octave", "-3", "must be from -2 to 7, not -3"),
        ("--octave", "8", "must be from -2 to 7, not 8"),
        ("--density", "0", "must be more than 0, so that a note plays"),
        ("--density", "1.5", "must be from 0 to 1, not 1.5"),
        ("--density", "lots", "'lots' is not a number"),
        ("--seed", "-1", "must be 0 or more, not -1"),
        ("--count", "0", "must be from 1 to 100, not 0"),
        ("--count", "101", "must be from 1 to 100, not 101"),
        ("--chords", "i VI Q", "'Q' is not a chord name such as F#m, D or Bbmaj7, or a numeral"),
        ("--chords", "", "a progression needs at least one chord, such as 'i VI III VII'"),
        ("--chords", "VIII", "'VIII' is not a chord name"),
    ],
)
def test_generate_refuses_a_bad_value(
    here: Path, capsys: pytest.CaptureFixture[str], option: str, value: str, message: str
) -> None:
    key = [] if option == "--key" else ["--key", "C minor"]
    error = usage_error(capsys, "generate", *key, option, value)

    assert f"argument {option}: {message}" in error
    assert not written(here)


def test_generate_needs_a_key(here: Path, capsys: pytest.CaptureFixture[str]) -> None:
    error = usage_error(capsys, "generate", "--style", "trap")

    assert "the following arguments are required: --key" in error


def test_a_tonic_alone_needs_a_style(here: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert melody("generate", "--key", "F#", "--count", "2") == 1
    assert capsys.readouterr().err == (
        "musictools: error: give a scale with the tonic, as in --key 'F# minor', "
        "or a --style to choose one\n"
    )
    assert not written(here)


@pytest.mark.parametrize("octave", ["-2", "7"])
@pytest.mark.parametrize("style", [None, *MELODY_STYLES], ids=str)
def test_the_lowest_and_highest_octaves_work(here: Path, style: Style | None, octave: str) -> None:
    chosen = [] if style is None else ["--style", style.value]
    assert melody("generate", "--key", "C minor", *chosen, "--seed", "1", "--octave", octave) == 0
    assert len(written(here)) == 1


def test_an_octave_too_high_for_the_key_is_reported(
    here: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert melody("generate", "--key", "B major", "--octave", "7") == 1
    assert capsys.readouterr().err == (
        "musictools: error: a range of 12 semitones from B7 goes past the top of the MIDI "
        "range; choose a lower octave\n"
    )
    assert not written(here)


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
    assert melody("generate", "--key", key, "--chords", chords, "--count", "3") == 1
    assert capsys.readouterr().err == f"musictools: error: {message}\n"
    assert not written(here)


def test_melody_needs_a_command(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exit_:
        melody()
    assert exit_.value.code == 2
    assert "the following arguments are required: COMMAND" in capsys.readouterr().err


def test_every_form_can_be_made(here: Path, capsys: pytest.CaptureFixture[str]) -> None:
    melody("generate", "--key", "C minor", "--count", "12", "--seed", "0")
    forms = re.findall(r"form (\S+), seed", capsys.readouterr().out)

    assert set(forms) == {str(form) for form in Form}
