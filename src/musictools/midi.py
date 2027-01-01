"""Write clips of notes to Standard MIDI Files that a DAW can import.

Times are in beats (quarter notes) and are kept exact, as whole numbers or fractions, so
a triplet or a swung 16th lands on the same tick however far into the clip it is. Each
time is rounded to the file's tick grid once, measured from the start of the clip, so
rounding never accumulates from one note to the next.
"""

import math
import numbers
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from fractions import Fraction
from os import PathLike
from pathlib import Path

TICKS_PER_BEAT = 480
"""Ticks per quarter note. Divides evenly into 16ths, 32nds and their triplets."""

DRUM_CHANNEL = 10
"""The General MIDI drum channel, counting channels from 1."""

type Beats = int | Fraction
"""A time or a length in beats. Floats are refused, because 1/3 of a beat is not exact."""

_MAX_DELTA = 0x0FFFFFFF  # the largest value a MIDI variable-length quantity can hold
_MAX_TEMPO = 0xFFFFFF  # microseconds per beat, stored in three bytes
_DENOMINATORS = (1, 2, 4, 8, 16, 32)

# Events at the same tick are written in this order. Note-offs come before note-ons, so a
# note that ends exactly where the next one on the same pitch starts does not cut it off.
_META, _NOTE_OFF, _NOTE_ON, _END_OF_TRACK = range(4)


def _beats(value: Beats, what: str) -> Fraction:
    if isinstance(value, bool) or not isinstance(value, int | Fraction):
        raise TypeError(
            f"{what} must be an int or a Fraction of a beat, not {value!r} "
            "(floats are refused so timings stay exact)"
        )
    return Fraction(value)


def _whole(value: int, what: str, low: int, high: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{what} must be an int, not {value!r}")
    if not low <= value <= high:
        raise ValueError(f"{what} must be from {low} to {high}, not {value}")
    return value


def _tick(beats: Fraction) -> int:
    return round(beats * TICKS_PER_BEAT)


@dataclass(frozen=True, slots=True, init=False)
class Note:
    """One note: a MIDI pitch, a start and a duration in beats, and a velocity."""

    pitch: int
    start: Fraction
    duration: Fraction
    velocity: int

    def __init__(self, pitch: int, start: Beats, duration: Beats, velocity: int = 100) -> None:
        start_ = _beats(start, "start")
        duration_ = _beats(duration, "duration")
        if start_ < 0:
            raise ValueError(f"start must not be negative, not {start_}")
        if duration_ <= 0:
            raise ValueError(f"duration must be positive, not {duration_}")
        object.__setattr__(self, "pitch", _whole(pitch, "pitch", 0, 127))
        object.__setattr__(self, "start", start_)
        object.__setattr__(self, "duration", duration_)
        object.__setattr__(self, "velocity", _whole(velocity, "velocity", 1, 127))

    @property
    def end(self) -> Fraction:
        return self.start + self.duration


def _check_tempo(tempo: float | Fraction | None) -> float | None:
    if tempo is None:
        return None
    if isinstance(tempo, bool) or not isinstance(tempo, numbers.Real):
        raise TypeError(f"tempo must be a number of beats per minute, not {tempo!r}")
    bpm = float(tempo)
    if not math.isfinite(bpm) or bpm <= 0 or not 1 <= round(60_000_000 / bpm) <= _MAX_TEMPO:
        raise ValueError(
            f"a MIDI file can't store a tempo of {tempo} BPM; it holds about 3.6 BPM and up"
        )
    return bpm


def _check_time_signature(signature: tuple[int, int] | None) -> tuple[int, int] | None:
    if signature is None:
        return None
    numerator, denominator = signature
    _whole(numerator, "time signature numerator", 1, 255)
    _whole(denominator, "time signature denominator", 1, 32)
    if denominator not in _DENOMINATORS:
        raise ValueError(
            f"time signature denominator must be one of {_DENOMINATORS}, not {denominator!r}"
        )
    return numerator, denominator


@dataclass(frozen=True, slots=True, init=False)
class Clip:
    """A loop of notes, ready to write as a MIDI file.

    `length` is the clip's full length in beats, and the file ends there even if the last
    notes end earlier, so a pattern that ends in a rest keeps its length. (Ableton Live
    ignores the file's end marker, so a silent note-off marks the end too.) Every note must
    start inside the clip; a note that runs past the end is cut short at it. `channel`
    counts from 1, and drum clips use `DRUM_CHANNEL`. Without a `tempo` or a
    `time_signature`, the file carries none and the DAW uses its own.
    """

    notes: tuple[Note, ...]
    length: Fraction
    name: str
    channel: int
    tempo: float | None
    time_signature: tuple[int, int] | None

    def __init__(  # noqa: PLR0913  (each is a separate, optional property of the file)
        self,
        notes: Iterable[Note],
        length: Beats,
        *,
        name: str = "",
        channel: int = 1,
        tempo: float | Fraction | None = None,
        time_signature: tuple[int, int] | None = None,
    ) -> None:
        notes_ = tuple(notes)
        length_ = _beats(length, "length")
        if length_ <= 0:
            raise ValueError(f"length must be positive, not {length_}")
        if _tick(length_) > _MAX_DELTA:
            raise ValueError(f"a clip of {length_} beats is too long for a MIDI file")
        for note in notes_:
            if not isinstance(note, Note):
                raise TypeError(f"notes must be Note values, not {note!r}")
            if note.start >= length_:
                raise ValueError(f"{note} starts at or after the end of the clip ({length_})")
        if not isinstance(name, str):
            raise TypeError(f"name must be a str, not {name!r}")
        object.__setattr__(self, "notes", notes_)
        object.__setattr__(self, "length", length_)
        object.__setattr__(self, "name", name)
        object.__setattr__(self, "channel", _whole(channel, "channel", 1, 16))
        object.__setattr__(self, "tempo", _check_tempo(tempo))
        object.__setattr__(self, "time_signature", _check_time_signature(time_signature))


def _note_spans(clip: Clip) -> list[tuple[int, int, int, int]]:
    """Each note as (pitch, on tick, off tick, velocity), with no overlap on a pitch.

    Where two notes on one pitch overlap, the earlier is cut short where the later starts,
    and where they start on the same tick only the one listed last is kept. A note is at
    least one tick long, but none runs past the end of the clip.
    """
    end = _tick(clip.length)
    spans: list[list[int]] = []
    sounding: dict[int, list[int]] = {}  # pitch -> the span of its latest note
    # Sort on the rounded tick, not the exact start: the stable sort then keeps the listed
    # order among notes that land on one tick, which is what decides the note kept.
    for note in sorted(clip.notes, key=lambda n: _tick(n.start)):
        on = _tick(note.start)
        off = min(max(_tick(note.end), on + 1), end)
        if off <= on:  # starts within half a tick of the end: nothing is left to play
            continue
        previous = sounding.get(note.pitch)
        if previous is not None and previous[2] > on:
            previous[2] = on
        span = [note.pitch, on, off, note.velocity]
        spans.append(span)
        sounding[note.pitch] = span
    return [(pitch, on, off, vel) for pitch, on, off, vel in spans if off > on]


def _events(clip: Clip) -> Iterator[tuple[int, int, int, bytes]]:
    """Every event as (tick, order at that tick, tie-break within the order, bytes)."""
    if clip.name:
        name = clip.name.encode()
        yield 0, _META, 0, b"\xff\x03" + _vlq(len(name)) + name
    if clip.time_signature is not None:
        numerator, denominator = clip.time_signature
        # Metronome clicks per beat of the signature, and 8 32nds to a quarter note.
        clocks = 96 // denominator
        log2 = denominator.bit_length() - 1
        yield 0, _META, 1, bytes([0xFF, 0x58, 4, numerator, log2, clocks, 8])
    if clip.tempo is not None:
        microseconds = round(60_000_000 / clip.tempo)
        yield 0, _META, 2, b"\xff\x51\x03" + microseconds.to_bytes(3, "big")
    channel = clip.channel - 1
    end = _tick(clip.length)
    spans = _note_spans(clip)
    for pitch, on, off, velocity in spans:
        yield on, _NOTE_ON, pitch, bytes([0x90 | channel, pitch, velocity])
        yield off, _NOTE_OFF, pitch, bytes([0x80 | channel, pitch, 64])
    # Ableton Live ignores the end-of-track event and sizes an imported clip by its last
    # note event, so a clip ending in a rest would come in short. A lone note-off at the
    # end, on a pitch the clip uses, is silent everywhere and makes Live keep the length.
    last = max(spans, key=lambda span: span[2], default=None)
    if last is None or last[2] < end:
        pitch = 60 if last is None else last[0]
        yield end, _NOTE_OFF, pitch, bytes([0x80 | channel, pitch, 0])
    yield end, _END_OF_TRACK, 0, b"\xff\x2f\x00"


def _vlq(value: int) -> bytes:
    """Encode a MIDI variable-length quantity: 7 bits a byte, high bit set on all but last."""
    if not 0 <= value <= _MAX_DELTA:
        raise ValueError(f"{value} does not fit in a MIDI variable-length quantity")
    groups = [value & 0x7F]
    value >>= 7
    while value:
        groups.append(0x80 | (value & 0x7F))
        value >>= 7
    return bytes(reversed(groups))


def midi_bytes(clip: Clip) -> bytes:
    """Encode a clip as a type 0 Standard MIDI File (one track) and return its bytes."""
    track = bytearray()
    now = 0
    for tick, _, _, data in sorted(_events(clip), key=lambda event: event[:3]):
        track += _vlq(tick - now) + data
        now = tick
    header = b"MThd" + (6).to_bytes(4, "big") + bytes([0, 0, 0, 1])
    header += TICKS_PER_BEAT.to_bytes(2, "big")
    return header + b"MTrk" + len(track).to_bytes(4, "big") + bytes(track)


def write_midi(clip: Clip, path: str | PathLike[str]) -> Path:
    """Write a clip to a `.mid` file, replacing any file already there, and return its path."""
    target = Path(path)
    target.write_bytes(midi_bytes(clip))
    return target
