# 808 bass lines

The bass generator writes an 808 line that follows the kicks of a generated drum pattern.
It regenerates those drums from their options rather than reading a drum MIDI file, which
lets the two parts stay aligned and reproducible.

## Make a matching pair

```bash
uv run musictools drums generate --preset trap-sparse-kick --seed 7
uv run musictools bass generate --key "F# minor" --preset trap-sparse-kick --seed 7
```

For an exact match, pass the same preset or style, seed, bar count, swing, and rolls to
both commands. The bass command prints the drum command that makes its matching drums.
Use the printed BPM for both files in your DAW.

## Rhythm and pitch

The first kick in each bar always starts a bass note; `--density` controls how many of the
other kicks do. Notes do not overlap. Their lengths and pitch movement depend on the
style, so styles can range from short, punchy lines to long notes with occasional octave,
fifth, or scale-step movement. With `--chords`, the bass follows one chord root per bar;
if a root is outside the key, it chooses a usable chord tone in the scale.

## Create alternate takes

```bash
uv run musictools bass generate --key "F# minor" --preset trap-sparse-kick --seed 7 --count 4
```

Each take is a different line over the same drums. `--take` selects the first take number;
`--count` writes consecutive takes. Keep the seed, preset, key, and take number if you want
to recreate one later.

## Play it in Ableton Live

Load an 808 synth or sampler on a MIDI track and drag the generated file into the same
scene or arrangement location as the matching drums. Notes are written at their true
pitch, in the low register normally used by an 808. If a sample plays too high or low,
adjust its root-note setting, transpose the clip, or change `--octave`. Turn glide or
portamento off if closely spaced notes slide unintentionally.
