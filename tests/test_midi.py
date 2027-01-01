import io
from collections.abc import Callable
from fractions import Fraction
from pathlib import Path

import mido
import pytest

from musictools.midi import (
    DRUM_CHANNEL,
    TICKS_PER_BEAT,
    Clip,
    Note,
    _vlq,
    midi_bytes,
    write_midi,
)

F = Fraction


def read_back(clip: Clip) -> mido.MidiFile:
    """Encode a clip and parse it again with mido, an independent MIDI reader."""
    return mido.MidiFile(file=io.BytesIO(midi_bytes(clip)))


def notes_in(midi: mido.MidiFile) -> list[tuple[int, int, int, int]]:
    """Every note as (pitch, on tick, off tick, velocity); fails on a hanging note.

    The one note-off allowed without a note is the end marker, at the clip's last tick.
    """
    tick = 0
    sounding: dict[int, tuple[int, int]] = {}
    notes = []
    for msg in midi.tracks[0]:
        tick += msg.time
        if msg.type == "note_on" and msg.velocity > 0:
            assert msg.note not in sounding, f"pitch {msg.note} started again while sounding"
            sounding[msg.note] = (tick, msg.velocity)
        elif msg.type in {"note_on", "note_off"}:
            if msg.note in sounding:
                on, velocity = sounding.pop(msg.note)
                notes.append((msg.note, on, tick, velocity))
            else:
                assert end_marker(midi) == msg, f"unpaired note-off at tick {tick}: {msg}"
    assert not sounding, f"notes left hanging: {sounding}"
    return sorted(notes)


def end_marker(midi: mido.MidiFile) -> mido.Message | None:
    """The lone note-off that marks the end of a clip for Ableton Live, if there is one."""
    events = [msg for msg in midi.tracks[0] if msg.type != "end_of_track"]
    last = events[-1] if events else None
    paired = sum(1 for m in events if m.type == "note_on" and m.velocity > 0)
    offs = sum(1 for m in events if m.type == "note_off")
    if last is None or last.type != "note_off" or offs == paired:
        return None
    assert midi.tracks[0][-1].time == 0, "the end marker must sit at the end of the clip"
    return last


def meta(midi: mido.MidiFile, kind: str) -> list[mido.MetaMessage]:
    return [msg for msg in midi.tracks[0] if msg.type == kind]


def total_ticks(midi: mido.MidiFile) -> int:
    return sum(msg.time for msg in midi.tracks[0])


def test_round_trip_keeps_notes_tempo_and_labels() -> None:
    clip = Clip(
        [Note(36, 0, F(1, 2), 110), Note(38, 1, F(1, 4), 90), Note(42, F(3, 2), F(1, 4), 64)],
        4,
        name="Boom bap",
        tempo=90,
        time_signature=(4, 4),
    )
    midi = read_back(clip)

    assert midi.type == 0
    assert midi.ticks_per_beat == TICKS_PER_BEAT
    assert len(midi.tracks) == 1
    assert notes_in(midi) == [(36, 0, 240, 110), (38, 480, 600, 90), (42, 720, 840, 64)]
    assert meta(midi, "track_name")[0].name == "Boom bap"
    assert mido.tempo2bpm(meta(midi, "set_tempo")[0].tempo) == pytest.approx(90, abs=1e-3)
    signature = meta(midi, "time_signature")[0]
    assert (signature.numerator, signature.denominator) == (4, 4)
    assert all(msg.channel == 0 for msg in midi.tracks[0] if not msg.is_meta)


def test_triplets_and_32nds_land_exactly_far_into_a_long_clip() -> None:
    bars = 64
    beats = bars * 4
    triplets = [Note(42, F(k, 3), F(1, 3)) for k in range(beats * 3)]
    thirty_seconds = [Note(46, F(k, 8), F(1, 8)) for k in range(beats * 8)]
    midi = read_back(Clip(triplets + thirty_seconds, beats))

    notes = notes_in(midi)
    assert [(on, off) for pitch, on, off, _ in notes if pitch == 42] == [
        (k * 160, (k + 1) * 160) for k in range(beats * 3)
    ]
    assert [(on, off) for pitch, on, off, _ in notes if pitch == 46] == [
        (k * 60, (k + 1) * 60) for k in range(beats * 8)
    ]


def test_times_off_the_grid_round_from_the_start_and_do_not_drift() -> None:
    sevenths = [Note(60, F(k, 7), F(1, 7)) for k in range(700)]
    notes = notes_in(read_back(Clip(sevenths, 100)))

    assert [on for _, on, _, _ in notes] == [round(F(k * 480, 7)) for k in range(700)]


def test_a_clip_that_ends_in_a_rest_keeps_its_full_length() -> None:
    midi = read_back(Clip([Note(36, 0, 1)], 16))

    assert total_ticks(midi) == 16 * TICKS_PER_BEAT
    assert midi.tracks[0][-1].type == "end_of_track"
    assert notes_in(midi) == [(36, 0, 480, 100)]


def test_a_clip_that_ends_in_a_rest_ends_with_a_silent_note_off_for_live() -> None:
    # Live sizes an imported clip by its last note event and ignores the end of track.
    clip = Clip([Note(38, 0, 1), Note(36, 1, 1)], 8, channel=DRUM_CHANNEL)
    marker = end_marker(read_back(clip))

    assert marker is not None
    assert (marker.note, marker.velocity, marker.channel) == (36, 0, DRUM_CHANNEL - 1)
    assert bytes([0x89, 36, 0, 0x00, 0xFF, 0x2F, 0x00]) in midi_bytes(clip)


def test_no_end_marker_when_a_note_already_ends_at_the_end() -> None:
    midi = read_back(Clip([Note(36, 0, 1), Note(38, 3, 1)], 4))

    assert end_marker(midi) is None
    assert notes_in(midi) == [(36, 0, 480, 100), (38, 1440, 1920, 100)]


def test_a_note_running_past_the_end_is_cut_at_the_end() -> None:
    midi = read_back(Clip([Note(48, 3, 4)], 4))

    assert notes_in(midi) == [(48, 1440, 1920, 100)]
    assert total_ticks(midi) == 1920


def test_overlapping_notes_on_one_pitch_cut_the_earlier_short() -> None:
    midi = read_back(Clip([Note(36, 0, 2), Note(36, 1, 1)], 4))

    assert notes_in(midi) == [(36, 0, 480, 100), (36, 480, 960, 100)]


def test_notes_on_one_pitch_starting_together_keep_the_last_listed() -> None:
    midi = read_back(Clip([Note(36, 0, 1, 50), Note(36, 0, 2, 120)], 4))

    assert notes_in(midi) == [(36, 0, 960, 120)]


def test_notes_on_one_pitch_rounding_to_one_tick_keep_the_last_listed() -> None:
    # The first starts later than the second, but by less than half a tick.
    midi = read_back(Clip([Note(36, F(1, 2000), 1, 50), Note(36, 0, 2, 120)], 4))

    assert notes_in(midi) == [(36, 0, 960, 120)]


def test_a_note_ending_where_the_next_starts_is_not_cut_off() -> None:
    midi = read_back(Clip([Note(38, 0, 1), Note(38, 1, 1)], 2))

    assert notes_in(midi) == [(38, 0, 480, 100), (38, 480, 960, 100)]


def test_notes_on_different_pitches_may_overlap() -> None:
    chord = [Note(60, 0, 2), Note(64, 0, 2), Note(67, 1, 1)]
    midi = read_back(Clip(chord, 2))

    assert notes_in(midi) == [(60, 0, 960, 100), (64, 0, 960, 100), (67, 480, 960, 100)]


def test_a_very_short_note_still_lasts_one_tick() -> None:
    midi = read_back(Clip([Note(42, 1, F(1, 10_000))], 2))

    assert notes_in(midi) == [(42, 480, 481, 100)]


def test_a_note_too_close_to_the_end_to_sound_is_dropped() -> None:
    midi = read_back(Clip([Note(42, 0, 1), Note(42, 4 - F(1, 2000), 1)], 4))

    assert notes_in(midi) == [(42, 0, 480, 100)]


def test_drum_clips_use_the_general_midi_drum_channel() -> None:
    midi = read_back(Clip([Note(36, 0, 1)], 4, channel=DRUM_CHANNEL))

    assert {msg.channel for msg in midi.tracks[0] if not msg.is_meta} == {DRUM_CHANNEL - 1}


def test_a_clip_without_labels_leaves_them_to_the_daw() -> None:
    midi = read_back(Clip([Note(36, 0, 1)], 4))

    assert meta(midi, "track_name") == []
    assert meta(midi, "set_tempo") == []
    assert meta(midi, "time_signature") == []


@pytest.mark.parametrize(("signature", "log2", "clocks"), [((4, 4), 2, 24), ((6, 8), 3, 12)])
def test_time_signature_bytes(signature: tuple[int, int], log2: int, clocks: int) -> None:
    data = midi_bytes(Clip([], 4, time_signature=signature))

    assert bytes([0xFF, 0x58, 4, signature[0], log2, clocks, 8]) in data


def test_an_empty_clip_is_a_silent_clip_of_its_length() -> None:
    midi = read_back(Clip([], 8))

    assert notes_in(midi) == []
    assert total_ticks(midi) == 8 * TICKS_PER_BEAT
    marker = end_marker(midi)
    assert marker is not None
    assert (marker.note, marker.velocity) == (60, 0)


def test_write_midi_writes_the_encoded_file(tmp_path: Path) -> None:
    clip = Clip([Note(36, 0, 1)], 4, name="Kick")
    path = write_midi(clip, tmp_path / "kick.mid")

    assert path == tmp_path / "kick.mid"
    assert path.read_bytes() == midi_bytes(clip)
    assert notes_in(mido.MidiFile(path)) == [(36, 0, 480, 100)]


def test_note_end_and_values() -> None:
    note = Note(60, F(1, 2), F(1, 3), 80)

    assert note.end == F(5, 6)
    assert note == Note(60, F(1, 2), F(1, 3), 80)
    assert isinstance(Note(60, 1, 2).start, Fraction)


def test_clip_stores_notes_as_a_tuple() -> None:
    clip = Clip((Note(36, k, 1) for k in range(4)), 4)

    assert clip.notes == tuple(Note(36, k, 1) for k in range(4))
    assert clip.length == F(4)


@pytest.mark.parametrize(
    ("make", "message"),
    [
        (lambda: Note(-1, 0, 1), "pitch must be from 0 to 127"),
        (lambda: Note(128, 0, 1), "pitch must be from 0 to 127"),
        (lambda: Note(60, 0, 1, 0), "velocity must be from 1 to 127"),
        (lambda: Note(60, 0, 1, 128), "velocity must be from 1 to 127"),
        (lambda: Note(60, 0, -1), "duration must be positive"),
        (lambda: Note(60, 0, 0), "duration must be positive"),
        (lambda: Note(60, -1, 1), "start must not be negative"),
        (lambda: Clip([], 0), "length must be positive"),
        (lambda: Clip([Note(60, 4, 1)], 4), "starts at or after the end"),
        (lambda: Clip([], 4, channel=0), "channel must be from 1 to 16"),
        (lambda: Clip([], 4, channel=17), "channel must be from 1 to 16"),
        (lambda: Clip([], 4, tempo=0), "can't store a tempo"),
        (lambda: Clip([], 4, tempo=3), "can't store a tempo"),
        (lambda: Clip([], 4, tempo=float("inf")), "can't store a tempo"),
        (lambda: Clip([], 4, time_signature=(0, 4)), "numerator must be from 1 to 255"),
        (lambda: Clip([], 4, time_signature=(4, 3)), "denominator must be one of"),
        (lambda: Clip([], 4, time_signature=(4, 64)), "denominator must be from 1 to 32"),
        (lambda: Clip([], 2**20), "too long for a MIDI file"),
    ],
)
def test_invalid_values_are_refused(make: Callable[[], object], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        make()


@pytest.mark.parametrize(
    ("make", "message"),
    [  # deliberately wrong types
        (lambda: Note(60, 0.5, 1), "start must be an int or a Fraction"),  # type: ignore[arg-type]
        (lambda: Note(60, 0, F(1, 3) * 1.0), "duration must be an int or a Fraction"),  # type: ignore[arg-type]
        (lambda: Note(True, 0, 1), "pitch must be an int"),
        (lambda: Note(60.0, 0, 1), "pitch must be an int"),  # type: ignore[arg-type]
        (lambda: Clip([(60, 0, 1)], 4), "notes must be Note values"),  # type: ignore[list-item]
        (lambda: Clip([], 4.0), "length must be an int or a Fraction"),  # type: ignore[arg-type]
        (lambda: Clip([], 4, name=None), "name must be a str"),  # type: ignore[arg-type]
        (lambda: Clip([], 4, tempo="90"), "tempo must be a number"),  # type: ignore[arg-type]
        (lambda: Clip([], 4, tempo=True), "tempo must be a number"),
        (lambda: Clip([], 4, time_signature=(4, 4.0)), "denominator must be an int"),  # type: ignore[arg-type]
    ],
)
def test_wrong_types_are_refused(make: Callable[[], object], message: str) -> None:
    with pytest.raises(TypeError, match=message):
        make()


def test_fractional_tempo_is_kept() -> None:
    midi = read_back(Clip([], 4, tempo=F(185, 2)))

    assert mido.tempo2bpm(meta(midi, "set_tempo")[0].tempo) == pytest.approx(92.5, abs=1e-3)


@pytest.mark.parametrize(
    ("value", "encoded"),
    [
        (0, b"\x00"),
        (0x40, b"\x40"),
        (0x7F, b"\x7f"),
        (0x80, b"\x81\x00"),
        (0x2000, b"\xc0\x00"),
        (0x3FFF, b"\xff\x7f"),
        (0x4000, b"\x81\x80\x00"),
        (0x1FFFFF, b"\xff\xff\x7f"),
        (0x200000, b"\x81\x80\x80\x00"),
        (0x0FFFFFFF, b"\xff\xff\xff\x7f"),
    ],
)
def test_variable_length_quantities_match_the_spec(value: int, encoded: bytes) -> None:
    assert _vlq(value) == encoded


@pytest.mark.parametrize("value", [-1, 0x10000000])
def test_variable_length_quantities_out_of_range(value: int) -> None:
    with pytest.raises(ValueError, match="variable-length quantity"):
        _vlq(value)
