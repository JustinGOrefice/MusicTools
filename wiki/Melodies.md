# Melodies

Melodies are generated in a key as four- or eight-bar MIDI phrases. A style sets the
available scales, register, rhythm, note lengths, and feel. Without a style, give a key
with a scale and the melody is played straight.

## Choose a key and style

```bash
uv run musictools melody scales
uv run musictools melody generate --key "F# minor" --style trap --seed 7
uv run musictools melody generate --key F# --style drill --bars 8 --seed 7
```

`melody scales` lists the scales and styles that use them. With a style, the key may be a
tonic alone (such as `F#`) and the style chooses the scale. Otherwise include the scale,
such as `F# minor` or `C phrygian`. `--bars` is 4 or 8, and `--count` can generate several
seeded alternatives.

## Follow chords

Pass one chord per bar with Roman numerals in the key or chord names:

```bash
uv run musictools melody generate --key "F# minor" --style trap --chords "i VI III VII"
uv run musictools melody generate --key "F# minor" --style trap --chords "F#m D A E"
```

Chord roots guide the phrase; chord tones are preferred while the melody stays within its
scale. Chords outside the key are allowed, but only their notes that also belong to the
chosen scale can be used. The complete progression syntax is documented in the README's
[following chords](https://github.com/JustinGOrefice/MusicTools#following-chords) section.

## Shape and reproduce a phrase

Use `--octave` to move the lowest tonic and `--density` to change how many eligible grid
steps start notes. Defaults are style-specific. Reuse the reported seed and same options
to make the same phrase; `--count N` creates N consecutive seeded variations.

MIDI notes are written at their true pitch. In Ableton Live, set the set tempo to the BPM
printed by MusicTools and drag the file onto a MIDI track with a suitable instrument.
Short styles such as Jersey club work best with a sound that has a quick attack and short
release; longer sounds can blur the notes.
