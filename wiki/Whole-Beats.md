# Whole beats

```
$ uv run musictools beat generate --key F# --style trap --seed 7
Wrote trap-sixteenth-hats-7-F#-phrygian/drums.mid
Wrote trap-sixteenth-hats-7-F#-phrygian/808.mid
Wrote trap-sixteenth-hats-7-F#-phrygian/melody.mid
trap-sixteenth-hats beat in F# phrygian: 4 bars at 145 BPM, seed 7
One command for each part. For another melody, change its --seed; for another 808, add --take 2:
  musictools drums generate --preset trap-sixteenth-hats --seed 7
  musictools bass generate --key "F# phrygian" --preset trap-sixteenth-hats --seed 7
  musictools melody generate --key "F# phrygian" --style trap --seed 7
```

`beat generate` makes the drums, an 808 line and a melody that belong together, each as its
own MIDI file:

- The 808 plays on the kicks of the drums.
- The 808 and the melody are in one key, and follow the same chords if you give any. From a
  tonic alone, like `F#`, the seed chooses one of the style's scales for both.
- All three have the same style, tempo and length, so they loop together.

The seed decides every random choice, so the same seed and options give the same beat, on
the [same versions](Getting-Started#install-and-generate) of MusicTools and Python.
Without `--seed`, a new seed is chosen and printed.

| Option | Default | |
| --- | --- | --- |
| `--key KEY` | (needed) | A key such as `"F# minor"`, `"C phrygian"` or `Bbm`, or a tonic alone, like `F#`, to let the seed choose one of the style's scales |
| `--style STYLE` or `--preset NAME` | (one is needed) | With `--style`, the seed picks one of the style's [drum presets](Drum-Patterns). With `--preset`, the 808 and the melody take that preset's style. |
| `--chords PROGRESSION` | none | Chords for the 808 and the melody to follow, one a bar, such as `"i VI III VII"`: see [Following chords](Melodies#following-chords) |
| `--bars N` | 4 | 4 or 8 |
| `--bpm BPM` | the middle of the preset's range | The tempo stored in the files, 20 to 999 |
| `--seed N` | a new one, printed | Any whole number from 0 |
| `--drum-map FILE` | General MIDI | A [custom drum map](Drum-Patterns#custom-drum-maps) for your kit |
| `--out FOLDER` | this folder | Where the beat's own folder goes. It is made if it is not there. |
| `--force` | off | Replace files already there. If one cannot be replaced, none are. Without it, if any of the three is there, none is written. |

The beat's folder is named after its preset, seed and key, so several beats can sit side by
side in the folder `--out` names.

## Changing one part

Each file is the same as the one its own command writes, and `beat generate` ends with those
three commands. Run one on its own, with other options, to change that part and keep the
rest. Put `uv run` in front of it, as for `beat generate`:

```bash
uv run musictools melody generate --key "F# phrygian" --style trap --seed 8
```

- **Another melody**: give the `melody` command another `--seed`, or `--count 5` for a few
  to choose from. `--octave` and `--density` change its register and how busy it is.
- **Another 808**: give the `bass` command `--take 2`, or `--count 5`. Keep its `--seed`:
  that is the drums' seed, and with another one the 808 can miss the kicks.
- **Other drums**: `--split` writes a file per drum. If you change the drums' `--preset`,
  `--seed`, `--bars`, `--swing` or `--rolls`, give the `bass` command the same, so that it
  still plays on the kicks. The melody always swings as its style does.

On their own, the commands name their files as they usually do, and put them in the current
folder unless you give `--out`.

See [Drum patterns](Drum-Patterns), [808 bass lines](808-Bass-Lines) and
[Melodies](Melodies) for everything each part can do.

## Importing a beat into Ableton Live

1. Make three MIDI tracks: a drum kit (a preset whose name starts with "Kit", since an
   empty Drum Rack plays nothing), an 808 and an instrument for the melody.
2. Set the tempo to the BPM `generate` printed.
3. Drag each file onto a clip slot on its track, all in the same scene, and launch the scene.

For which note plays which drum, see [Drum patterns](Drum-Patterns). For tuning an 808
sample, see [Importing bass lines](808-Bass-Lines#importing-bass-lines-into-ableton-live).
