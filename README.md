# MusicTools

Command-line tools for making hip hop beats. MusicTools generates drum patterns, melodies,
and 808 bass lines as MIDI files you can drag into Ableton Live or another DAW.

The project is in early development; the drum, melody, and bass generators work. Generation
is local and deterministic when you provide a seed, so you can reproduce a file from its
command and options with the same version of MusicTools and Python.

## How it works

Drums start from a preset and get the selected style's groove. Melodies use a key and can
follow a chord progression. Bass lines follow drum kicks by regenerating the drum pattern
from the same options, rather than reading a drum MIDI file.

## Quick start

Install [uv](https://docs.astral.sh/uv/), then run these commands from the repository:

```bash
uv sync
uv run musictools drums generate --preset trap-sparse-kick --seed 7
uv run musictools melody generate --key "F# minor" --style trap --seed 7
uv run musictools bass generate --key "F# minor" --preset trap-sparse-kick --seed 7
```

Each command writes a MIDI file to the current directory. The seed and options let you
make the same material again; use the same drum preset, seed, length, swing, and rolls for
matching drums and bass. Start with the [Getting started guide](https://github.com/JustinGOrefice/MusicTools/wiki/Getting-Started)
for a walkthrough and DAW import notes.

## Documentation

Everything beyond this overview and quick start is in the **[MusicTools wiki](https://github.com/JustinGOrefice/MusicTools/wiki)**.
Its pages are maintained in [`wiki/`](wiki) and published from there after changes reach
`main`, so edit the source files in a pull request rather than editing the hosted Wiki.

### Make music

- [Getting started](https://github.com/JustinGOrefice/MusicTools/wiki/Getting-Started)
- [Drum patterns](https://github.com/JustinGOrefice/MusicTools/wiki/Drum-Patterns)
- [Melodies](https://github.com/JustinGOrefice/MusicTools/wiki/Melodies)
- [808 bass lines](https://github.com/JustinGOrefice/MusicTools/wiki/808-Bass-Lines)
- [Music theory](https://github.com/JustinGOrefice/MusicTools/wiki/Music-Theory)

### Work on MusicTools

- [Development](https://github.com/JustinGOrefice/MusicTools/wiki/Development)
- [Contributing](https://github.com/JustinGOrefice/MusicTools/wiki/Contributing)

## License

[MIT](LICENSE)
