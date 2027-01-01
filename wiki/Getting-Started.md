# Getting started

MusicTools is a Python command-line tool that writes Standard MIDI files. You do not need
a DAW installed to generate files, but you will need an instrument or drum kit in a DAW to
hear them.

## Install and generate

Install [uv](https://docs.astral.sh/uv/), then, from a terminal in the repository:

```bash
uv sync
uv run musictools beat generate --key "F# minor" --style trap --seed 7
```

The command writes drums, an 808 line and a melody that match, as `drums.mid`, `808.mid` and
`melody.mid` in a folder named after the beat, and prints its preset, key, tempo, and seed.
A fixed seed makes the same output again when the options are unchanged. Leave out `--seed`
to get a new beat; the chosen seed is printed so you can reuse it. See
[Whole beats](Whole-Beats) for its options, and for how to change one part and keep the rest.

That holds until you update MusicTools or move to another version of Python, such as from
3.15 to 3.16. After that, the same seed can make a different file: a style may have been
tuned, and Python does not promise that its random choices stay the same between versions.
So keep the MIDI files you like, not only their seeds.

You can also make each part on its own. Start with the drums, which go in
`trap-sparse-kick-7.mid`:

```bash
uv run musictools drums generate --preset trap-sparse-kick --seed 7
```

Make a melody in the same style:

```bash
uv run musictools melody generate --key "F# minor" --style trap --seed 7
```

Make an 808 line over a generated drum preset:

```bash
uv run musictools bass generate --key "F# minor" --preset trap-sparse-kick --seed 7
```

For the bass and drums to match, use the same preset, seed, bar count, swing, and rolls,
and make both on the same versions. The bass command prints the matching drum command.

## Bring the files into a DAW

For Ableton Live, create a MIDI track, load an instrument (or Drum Rack), then drag the
`.mid` file onto a clip slot or into Arrangement View. Set the Live set to the BPM printed
by MusicTools: Live uses the set tempo when playing a MIDI clip, even if the MIDI file
contains its own tempo.

For drums, General MIDI is the default note map. Some instruments used by a pattern,
including tambourine, cowbell, and shaker, are outside the first 16 Drum Rack pads shown
by Live. Add a sound to the corresponding pad or use a custom drum map. See [Drum
patterns](Drum-Patterns) for details.

## Find options

```bash
uv run musictools --help
uv run musictools beat --help
uv run musictools drums --help
uv run musictools melody --help
uv run musictools bass --help
```

See [Whole beats](Whole-Beats), [Drum patterns](Drum-Patterns), [Melodies](Melodies), and
[808 bass lines](808-Bass-Lines) for full option tables, preset and style details, and
Ableton Live note mappings.
