import io
from fractions import Fraction

import mido
import pytest

from musictools.drums import (
    GENERAL_MIDI,
    HIT_LENGTH,
    DrumMap,
    Instrument,
    parse_pattern,
    repeat,
    to_clip,
)
from musictools.midi import DRUM_CHANNEL, Note, midi_bytes

F = Fraction
KICK, SNARE, HAT = Instrument.KICK, Instrument.SNARE, Instrument.CLOSED_HAT

PATTERN = parse_pattern("""
    kick   x...|....|..x.|....
    snare  ....|X...|....|o...
    hat    x.x.|x.x.|x.x.|x.x.
    crash  ....|....|....|....
""")


def notes(*triples: tuple[int, Fraction | int, int]) -> list[Note]:
    return sorted(
        (Note(pitch, start, HIT_LENGTH, velocity) for pitch, start, velocity in triples),
        key=by_time,
    )


def by_time(note: Note) -> tuple[Fraction, int]:
    return note.start, note.pitch


def test_to_clip_with_general_midi() -> None:
    clip = to_clip(PATTERN, name="Boom bap", tempo=90)

    assert sorted(clip.notes, key=by_time) == notes(
        (36, 0, 100), (36, F(5, 2), 100), (38, 1, 127), (38, 3, 50),
        *[(42, F(k, 2), 100) for k in range(8)],
    )  # fmt: skip
    assert clip.length == 4
    assert clip.channel == DRUM_CHANNEL
    assert clip.time_signature == (4, 4)
    assert (clip.name, clip.tempo) == ("Boom bap", 90)


def test_to_clip_with_a_custom_map() -> None:
    kit = DrumMap({KICK: "C2", SNARE: "D2", HAT: "F#2"})
    clip = to_clip(PATTERN, kit)

    assert {note.pitch for note in clip.notes} == {48, 50, 54}
    assert sorted(n.start for n in clip.notes if n.pitch == 50) == [1, 3]


def test_a_map_missing_instruments_the_pattern_plays_is_refused() -> None:
    kit = DrumMap({KICK: 36})

    # The crash row is all rests, so the map needn't have it.
    with pytest.raises(ValueError, match=r"the drum map has no note for snare, hat; add them"):
        to_clip(PATTERN, kit)


def test_a_longer_pattern_makes_a_longer_clip_that_reads_back() -> None:
    clip = to_clip(repeat(PATTERN, 4), GENERAL_MIDI)
    midi = mido.MidiFile(file=io.BytesIO(midi_bytes(clip)))

    assert clip.length == 16
    assert sum(msg.time for msg in midi.tracks[0]) == 16 * 480
    on = [msg for msg in midi.tracks[0] if msg.type == "note_on"]
    assert len(on) == 4 * 12
    assert {msg.channel for msg in on} == {DRUM_CHANNEL - 1}
