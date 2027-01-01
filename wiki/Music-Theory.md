# Music theory

MusicTools uses keys, scales, and chord progressions to keep generated melodies and bass
lines musically related. This page is a brief guide to the terms used by the commands;
it does not require formal theory knowledge.

## Keys and scales

A tonic is the note a key is named after. The scale tells MusicTools which notes belong
with that tonic. For example, `F# minor` means F-sharp is the tonic and the natural minor
scale supplies the note set. A style can choose a scale for you, so `--key F# --style
trap` supplies a tonic and lets the trap style choose one of its scales.

See the available choices with:

```bash
uv run musictools melody scales
```

## Chords and Roman numerals

A progression can be written as chord names (`F#m D A E`) or Roman numerals relative to
the key (`i VI III VII`). Uppercase numerals conventionally indicate major chords and
lowercase numerals minor chords. Give one chord per bar with `--chords`:

```bash
uv run musictools melody generate --key "F# minor" --style trap --chords "i VI III VII"
```

The melody uses chord roots to guide each bar and favors available chord tones. The bass
uses the chord root as its bar's anchor while still choosing playable tones from the
scale. If a progression contains notes outside the key, the generators use only the
compatible notes they can play. A chord with none of the key's notes is refused.

## MIDI pitch and octave names

MusicTools writes true MIDI pitches. Its octave names follow Ableton Live's convention:
middle C is C3. The `--octave` option changes the register of generated notes; it does not
change the key or scale.
