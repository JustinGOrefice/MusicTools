"""Phrases: a 4 or 8 bar loop built by repeating a motif and varying it.

A phrase has four sections, each as long as its motif: a 4-bar phrase is built from a
one-bar motif and an 8-bar phrase from a two-bar one. Its form names what each section
plays. The last section ends on the tonic or the fifth, so the loop comes round cleanly.

Over a chord progression, a section is shaped for the chords where it first plays, and
wherever it plays, its notes on beats 1 and 3 are fitted to the chords there. The phrase
then ends on the last chord's root or fifth.

With legato settings, a note held to the end of its section carries on over into the
next one, until the next note starts.
"""

import random
import re
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, replace
from enum import StrEnum
from fractions import Fraction
from itertools import pairwise

from musictools.checks import check_int
from musictools.melody.harmony import (
    chord_homes,
    chord_tones,
    chords_by_bar,
    fit_to_chords,
    progression_in_key,
    strong_beats,
)
from musictools.melody.motif import beat_velocity, check_key, motif_notes
from musictools.melody.pitch import walk
from musictools.melody.rhythm import note_lengths, onsets, open_steps
from musictools.melody.settings import MotifSettings
from musictools.midi import BEATS_PER_BAR, Clip, Note
from musictools.theory import HIGHEST_PITCH, LOWEST_PITCH, Chord, Key, Numeral

type Section = tuple[Note, ...]
"""The notes of one section, in time order, timed from the section's start."""

PHRASE_BARS = (4, 8)
"""The lengths a phrase can be, in bars."""

SECTIONS = 4
"""Sections to a phrase, a letter of the form each."""

VARIATION_ROOM = 12
"""How far beyond the motif's range a variation may take a note, in semitones."""

_OCTAVE = 12
_HOME_INTERVALS = (0, 7)  # the tonic and the fifth
_SHIFTS = (-2, -1, 1, 2)
_FALLBACK_SHIFTS = (1, -1, 2, -2, 3, -3)


class Form(StrEnum):
    """What each of a phrase's four sections plays.

    A is the motif. A' and A'' are two different light variations of it: moved up or down
    the scale or by an octave, or with a note left out or added. B keeps the motif's first
    half and gives it a new second half.
    """

    AAAB = "AAAB"
    ABAB = "ABAB"
    AA1AA2 = "AA'AA''"

    @property
    def sections(self) -> tuple[str, ...]:
        """The label of each section, such as ("A", "A'", "A", "A''")."""
        return tuple(re.findall(r"[A-Z]'*", self.value))


@dataclass(frozen=True, slots=True)
class _Context:
    key: Key
    settings: MotifSettings
    reach: tuple[int, ...]  # the notes of the key a variation may use, lowest first
    length: Fraction  # of one section, in beats
    homes: frozenset[int]  # the pitch classes the phrase can end on
    tones: tuple[frozenset[int], ...] | None  # each bar's chord tones, if there are chords

    def harmony(self, position: int) -> Callable[[Fraction], frozenset[int]] | None:
        """The chord tones at a time in the section at `position`, if there are chords."""
        tones = self.tones
        if tones is None:
            return None
        first = position * self.settings.bars
        return lambda start: tones[first + int(start // BEATS_PER_BAR)]


def _with_pitch(note: Note, pitch: int) -> Note:
    return Note(pitch, note.start, note.duration, note.velocity)


def _cut(note: Note, at: Fraction) -> Note:
    return Note(note.pitch, note.start, at - note.start, note.velocity)


def _shift(section: Section, ctx: _Context, degrees: int) -> Section | None:
    """The section moved `degrees` scale notes up or down, unless a note leaves the reach."""
    indices = [ctx.reach.index(note.pitch) + degrees for note in section]
    if not all(0 <= index < len(ctx.reach) for index in indices):
        return None
    return tuple(
        _with_pitch(note, ctx.reach[index]) for note, index in zip(section, indices, strict=True)
    )


def _move(section: Section, ctx: _Context, rng: random.Random) -> Section | None:
    """The section moved one or two scale notes up or down."""
    return _shift(section, ctx, rng.choice(_SHIFTS))


def _octave(section: Section, ctx: _Context, rng: random.Random) -> Section | None:
    """The section an octave up or down, whichever keeps it in reach, or either."""
    lowest, highest = ctx.reach[0], ctx.reach[-1]
    moves = [
        move
        for move in (_OCTAVE, -_OCTAVE)
        if all(lowest <= note.pitch + move <= highest for note in section)
    ]
    if not moves:
        return None
    move = rng.choice(moves)
    return tuple(_with_pitch(note, note.pitch + move) for note in section)


def _drop(section: Section, ctx: _Context, rng: random.Random) -> Section | None:
    """The section with one of its notes left out, unless it has only one."""
    if len(section) < 2:  # noqa: PLR2004  (leave at least one note)
        return None
    index = rng.randrange(len(section))
    return section[:index] + section[index + 1 :]


def _free_steps(section: Section, ctx: _Context) -> list[Fraction]:
    """The grid steps in the section where no note starts, of those the settings let a
    note start on."""
    s = ctx.settings
    taken = {note.start for note in section}
    return [step for step in open_steps(ctx.length, s.grid, s.starts_on) if step not in taken]


def _add_at(section: Section, ctx: _Context, rng: random.Random, start: Fraction) -> Section:
    """The section with a note added at `start`, a scale step from the note before it (or
    after it, if it comes first), held until the next note. A note sounding at `start` is
    cut short there."""
    before = [note for note in section if note.start < start]
    after = [note for note in section if note.start > start]
    index = ctx.reach.index((before[-1] if before else after[0]).pitch)
    direction = rng.choice((-1, 1))
    if not 0 <= index + direction < len(ctx.reach):
        direction = -direction
    end = after[0].start if after else ctx.length
    added = Note(ctx.reach[index + direction], start, end - start, beat_velocity(rng, start))
    if before and before[-1].end > start:
        before[-1] = _cut(before[-1], start)
    return (*before, added, *after)


def _add(section: Section, ctx: _Context, rng: random.Random) -> Section | None:
    """The section with a note added on a grid step where none starts, if there is one."""
    free = _free_steps(section, ctx)
    if not free:
        return None
    return _add_at(section, ctx, rng, rng.choice(free))


def _new_ending(section: Section, ctx: _Context, rng: random.Random, position: int) -> Section:
    """The section's first half, then a new second half that carries on from it.

    The new half has the motif's settings and at least one note: if its rhythm gives it
    none, one goes on the first step from the middle that the settings let a note start
    on. It follows the chords of the section at `position`, if there are any. A note held
    across the middle is cut short there.
    """
    half = ctx.length / 2
    kept = [note if note.end <= half else _cut(note, half) for note in section if note.start < half]
    s = ctx.settings
    made = onsets(rng, s.bars, s.grid, s.density, s.syncopation, starts_on=s.starts_on)
    starts = [t for t in made if t >= half]
    starts = starts or [next(t for t in open_steps(ctx.length, s.grid, s.starts_on) if t >= half)]
    lengths = note_lengths(rng, starts, ctx.length, s.grid, s.staccato)
    harmony = ctx.harmony(position)
    chords = None if harmony is None else [harmony(start) for start in starts]
    after = kept[-1].pitch if kept else None
    pitches = walk(rng, ctx.key, starts, s, after=after, harmony=chords)
    new = [
        Note(pitch, start, length, beat_velocity(rng, start))
        for pitch, start, length in zip(pitches, starts, lengths, strict=True)
    ]
    return (*kept, *new)


def home_pitch_classes(key: Key) -> frozenset[int]:
    """The key's tonic and fifth, as pitch classes: where a phrase can come to rest."""
    return frozenset(
        pitch_class
        for interval, pitch_class in zip(key.scale.intervals, key.pitch_classes, strict=True)
        if interval in _HOME_INTERVALS
    )


def _resolve(section: Section, ctx: _Context, rng: random.Random) -> Section:
    """The section with its last note moved to the nearest tonic or fifth, or over chords
    the last chord's root or fifth (the lower if two are as near). If no note starts in
    the section's last bar, a note is added to do it, cutting short any note held into the
    bar. It goes on the bar's first beat, or if the settings let no note start there, on
    the first step they do, and is held to the section's end."""
    notes = list(section)
    last_bar = ctx.length - BEATS_PER_BAR
    if notes[-1].start < last_bar:
        if notes[-1].end > last_bar:
            notes[-1] = _cut(notes[-1], last_bar)
        s = ctx.settings
        first = next(t for t in open_steps(ctx.length, s.grid, s.starts_on) if t >= last_bar)
        notes.append(Note(notes[-1].pitch, first, ctx.length - first, beat_velocity(rng, first)))
    last = notes[-1]
    home = min(
        (pitch for pitch in ctx.reach if pitch % _OCTAVE in ctx.homes),
        key=lambda pitch: (abs(pitch - last.pitch), pitch),
    )
    notes[-1] = _with_pitch(last, home)
    return tuple(notes)


_VARIATIONS: tuple[Callable[[Section, _Context, random.Random], Section | None], ...] = (
    _move,
    _octave,
    _drop,
    _add,
)


def _candidates(
    label: str, motif: Section, ctx: _Context, rng: random.Random, position: int
) -> Iterator[Section]:
    """What a section labelled B, A' or A'' could play, the one to try first first.

    B tries a new ending, for where it first plays, at `position`; then every label tries
    the light variations in a random order.
    If those all come out the same as a section already made, the fallbacks after them
    always hold something new: each shift up to 3 scale notes is a different section, and
    so is a note added at each free step.
    """
    if label.startswith("B"):
        yield _new_ending(motif, ctx, rng, position)
    for vary in rng.sample(_VARIATIONS, len(_VARIATIONS)):
        varied = vary(motif, ctx, rng)
        if varied is not None:
            yield varied
    for degrees in _FALLBACK_SHIFTS:
        shifted = _shift(motif, ctx, degrees)
        if shifted is not None:
            yield shifted
    for start in _free_steps(motif, ctx):
        yield _add_at(motif, ctx, rng, start)


def _held_over(
    notes: Sequence[Note], length: Fraction, tones: Sequence[frozenset[int]] | None = None
) -> list[Note]:
    """The notes, in time order, with each one that lasts to the end of its section (a
    multiple of `length` beats) held on until the next note starts, as a lead played
    legato is. The last note stays as it is.

    `tones` gives each bar's chord tones, if there are chords. A note is then held on
    only if the chords it would sound over on beats 1 and 3 share a note, so that it can
    be fitted to them all; otherwise it still stops at the section's end.
    """
    held = list(notes)
    for index, (note, following) in enumerate(pairwise(notes)):
        if note.end % length or following.start == note.end:
            continue
        longer = Note(note.pitch, note.start, following.start - note.start, note.velocity)
        if tones is not None:
            under = [tones[beat // BEATS_PER_BAR] for beat in strong_beats(longer)]
            if under and not frozenset.intersection(*under):
                continue
        held[index] = longer
    return held


def build_phrase(  # noqa: PLR0913  (chords are an optional extra)
    rng: random.Random,
    key: Key,
    form: Form,
    bars: int,
    settings: MotifSettings,
    *,
    chords: Sequence[Chord] | None = None,
) -> Clip:
    """A phrase of `bars` (4 or 8) in `form`, drawing every random choice from `rng`.

    The motif is made with `settings`, except that its length is a quarter of the
    phrase's. Each label of the form is made once, and plays the same wherever it comes;
    a label is never the same as one made before it. The form's last label ends on the
    tonic or fifth.

    With `chords`, one for each bar, each label is made for the chords where it first
    plays, and wherever it plays, its notes on beats 1 and 3 are fitted to the chords
    there (see `musictools.melody.harmony.fit_to_chords`). It ends on the last chord's
    root or fifth.

    With `settings.legato`, a note held to the end of its section carries on until the
    next note starts, over chords only where it can fit them all (see `_held_over`).
    """
    if chords is not None and len(chords) != bars:
        raise ValueError(f"a phrase of {bars} bars needs a chord for each, not {len(chords)}")
    section_bars = bars // SECTIONS
    settings = replace(settings, bars=section_bars)
    low, high = settings.pitch_range(key)
    reach = key.pitches(
        max(LOWEST_PITCH, low - VARIATION_ROOM), min(HIGHEST_PITCH, high + VARIATION_ROOM)
    )
    length = Fraction(section_bars * BEATS_PER_BAR)
    if chords is None:
        homes, tones = home_pitch_classes(key), None
    else:
        homes, tones = chord_homes(chords[-1], key), tuple(chord_tones(c, key) for c in chords)
    ctx = _Context(key, settings, tuple(reach), length, homes, tones)
    motif = tuple(motif_notes(rng, key, settings, ctx.harmony(0)))
    final = form.sections[-1]
    made: dict[str, Section] = {}
    for position, label in enumerate(form.sections):
        if label in made:
            continue
        if label == "A":
            options: Iterator[Section] = iter([motif])
        else:
            options = _candidates(label, motif, ctx, rng, position)
        if label == final:
            options = (_resolve(option, ctx, rng) for option in options)
        made[label] = next(option for option in options if option not in made.values())
    notes = [
        Note(note.pitch, index * length + note.start, note.duration, note.velocity)
        for index, label in enumerate(form.sections)
        for note in made[label]
    ]
    if settings.legato:
        notes = _held_over(notes, length, tones)
    if tones is not None:
        notes = fit_to_chords(notes, tones, reach)
    return Clip(notes, bars * BEATS_PER_BAR, time_signature=(BEATS_PER_BAR, 4))


def generate_phrase(  # noqa: PLR0913  (each is a separate option, all but two keywords)
    key: Key,
    seed: int,
    *,
    bars: int = 4,
    form: Form = Form.AAAB,
    settings: MotifSettings | None = None,
    chords: str | Sequence[Chord | Numeral] | None = None,
) -> Clip:
    """A 4 or 8 bar phrase in `key`, one note at a time, as a clip in 4/4.

    It repeats a motif in `form`, and its last bar comes to rest on the tonic or fifth.
    The seed decides every random choice, so the same key, seed, form and settings
    always give the same phrase. See `build_phrase`.

    `chords` is a progression for the phrase to follow, a chord a bar, such as
    "i VI III VII" or "F#m D A E" (see `musictools.melody.harmony`).
    """
    check_key(key)
    check_int(seed, "seed")
    if check_int(bars, "bars") not in PHRASE_BARS:
        raise ValueError(f"a phrase must be 4 or 8 bars, not {bars}")
    if not isinstance(form, Form):
        raise TypeError(f"form must be a Form, such as Form.AAAB, not {form!r}")
    if settings is None:
        settings = MotifSettings()
    by_bar = None if chords is None else chords_by_bar(progression_in_key(chords, key), bars)
    return build_phrase(random.Random(seed), key, form, bars, settings, chords=by_bar)
