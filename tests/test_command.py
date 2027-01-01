import errno
import io
import os
import shlex
import sys
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
from fractions import Fraction
from pathlib import Path
from typing import Any

import pytest

from musictools.command import CommandError, command_text, named_midi, write_files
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


# Replacing files: all of them, or none


NAMES = ("drums.mid", "808.mid", "melody.mid")


@pytest.fixture
def here(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.chdir(tmp_path)
    return tmp_path


def old(name: str) -> bytes:
    return f"the old {name}, longer than what replaces it".encode()


def new(name: str) -> bytes:
    return f"new {name}".encode()


def write_new(*, force: bool = True) -> None:
    write_files([(Path(name), new(name)) for name in NAMES], force=force)


def contents(folder: Path) -> dict[str, bytes]:
    """Every file in a folder, with what it holds: a temporary file would show up too."""
    return {path.name: path.read_bytes() for path in folder.iterdir() if path.is_file()}


@contextmanager
def read_only(path: Path) -> Iterator[None]:
    path.chmod(0o444)
    if os.access(path, os.W_OK):
        pytest.skip("this user can write to read-only files")
    yield
    path.chmod(0o644)


@contextmanager
def locked(path: Path) -> Iterator[None]:
    """Hold a file open as a Windows program that shares it with no other does."""
    if sys.platform != "win32":
        pytest.skip("only Windows locks open files")
    import _winapi

    handle = _winapi.CreateFile(
        str(path), _winapi.GENERIC_READ, 0, _winapi.NULL, _winapi.OPEN_EXISTING, 0, _winapi.NULL
    )
    yield
    _winapi.CloseHandle(handle)


@contextmanager
def a_folder(path: Path) -> Iterator[None]:
    path.unlink()
    path.mkdir()
    yield


def fill_disk(monkeypatch: pytest.MonkeyPatch, name: str, *, full: Callable[[bytes], bool]) -> None:
    """Make writing what `full` picks out to the named file fail when a few bytes are in."""

    class FullDisk(io.FileIO):
        def write(self, data: Any, /) -> int:
            if full(bytes(data)):
                super().write(bytes(data)[:3])
                raise OSError(errno.ENOSPC, "No space left on device")
            return super().write(data)

    real = Path.open

    def opened(path: Path, mode: str = "r", *args: Any, **kwargs: Any) -> Any:
        if path.name == name and mode == "wb":
            return io.BufferedWriter(FullDisk(path, mode))
        return real(path, mode, *args, **kwargs)

    monkeypatch.setattr(Path, "open", opened)


def test_force_replaces_every_file(here: Path) -> None:
    for name in NAMES[:2]:
        (here / name).write_bytes(old(name))

    write_new()

    assert contents(here) == {name: new(name) for name in NAMES}


@pytest.mark.parametrize("name", NAMES)
@pytest.mark.parametrize("blocked", [read_only, locked, a_folder])
def test_no_file_is_replaced_if_one_cannot_be(
    here: Path, name: str, blocked: Callable[[Path], AbstractContextManager[None]]
) -> None:
    for each in NAMES:
        (here / each).write_bytes(old(each))

    with blocked(here / name), pytest.raises(CommandError) as failure:
        write_new()

    on_linux = blocked is a_folder and sys.platform != "win32"
    reason = "Is a directory" if on_linux else "Permission denied"
    assert str(failure.value) == f"cannot write {name}: {reason}"
    assert sorted(path.name for path in here.iterdir()) == sorted(NAMES)
    assert contents(here) == {each: old(each) for each in NAMES if (here / each).is_file()}


@pytest.mark.parametrize("name", NAMES)
def test_files_already_replaced_are_put_back_if_a_later_one_fails(
    here: Path, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    for each in NAMES:
        (here / each).write_bytes(old(each))
    fill_disk(monkeypatch, name, full=lambda data: data == new(name))

    with pytest.raises(CommandError) as failure:
        write_new()

    assert str(failure.value) == f"cannot write {name}: No space left on device"
    assert contents(here) == {each: old(each) for each in NAMES}


def test_files_that_were_not_there_are_removed_if_a_later_one_fails(
    here: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (here / "808.mid").write_bytes(old("808.mid"))
    fill_disk(monkeypatch, "melody.mid", full=lambda _: True)

    with pytest.raises(CommandError, match=r"^cannot write melody\.mid: No space left on device$"):
        write_new()

    assert contents(here) == {"808.mid": old("808.mid")}


def test_a_file_that_cannot_be_put_back_is_named(
    here: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in NAMES:
        (here / name).write_bytes(old(name))
    fill_disk(monkeypatch, "808.mid", full=lambda _: True)

    with pytest.raises(CommandError) as failure:
        write_new()

    assert str(failure.value) == (
        "cannot write 808.mid: No space left on device; could not put back 808.mid"
    )
    assert (here / "drums.mid").read_bytes() == old("drums.mid")
    assert (here / "melody.mid").read_bytes() == old("melody.mid")


def test_stopping_the_command_puts_the_files_back(
    here: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in NAMES:
        (here / name).write_bytes(old(name))
    real = Path.open

    def stopped(path: Path, mode: str = "r", *args: Any, **kwargs: Any) -> Any:
        if path.name == "melody.mid" and mode == "wb":
            raise KeyboardInterrupt
        return real(path, mode, *args, **kwargs)

    monkeypatch.setattr(Path, "open", stopped)

    with pytest.raises(KeyboardInterrupt):
        write_new()

    assert contents(here) == {name: old(name) for name in NAMES}


def test_without_force_the_files_written_before_a_failure_stay(
    here: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = Path.open

    def refuse(path: Path, mode: str = "r", *args: Any, **kwargs: Any) -> Any:
        if path.name == "melody.mid":
            raise PermissionError(errno.EACCES, "Permission denied")
        return real(path, mode, *args, **kwargs)

    monkeypatch.setattr(Path, "open", refuse)

    with pytest.raises(CommandError, match=r"^cannot write melody\.mid: Permission denied$"):
        write_new(force=False)

    assert contents(here) == {name: new(name) for name in NAMES[:2]}
