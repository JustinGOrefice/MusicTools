import pytest

from musictools import __version__
from musictools.cli import main


def test_version(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert capsys.readouterr().out.strip() == f"musictools {__version__}"


def test_help_lists_the_commands(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["--help"])
    assert exc.value.code == 0
    out = capsys.readouterr().out
    assert "beat      drums, an 808 line and a melody that match" in out
    assert "drums     hip hop drum patterns" in out
    assert "melody    melodies in a key" in out
    assert "bass      808 bass lines on a drum pattern's kicks" in out


@pytest.mark.parametrize(
    "argv",
    [[], ["beat"], ["drums"], ["melody"], ["bass"]],
    ids=[
        "musictools",
        "musictools beat",
        "musictools drums",
        "musictools melody",
        "musictools bass",
    ],
)
def test_a_command_is_needed(capsys: pytest.CaptureFixture[str], argv: list[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(argv)
    assert exc.value.code == 2
    assert "the following arguments are required: COMMAND" in capsys.readouterr().err


def test_an_unknown_command_is_refused(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["chords"])
    assert exc.value.code == 2
    assert "invalid choice: 'chords'" in capsys.readouterr().err
