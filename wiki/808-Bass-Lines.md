# 808 bass lines

```
$ uv run musictools bass generate --key "F# minor" --preset trap-sparse-kick --seed 7 --count 3 --out 808/
Wrote 808/trap-sparse-kick-7-808-F#-minor-take-1.mid: F# minor, take 1
Wrote 808/trap-sparse-kick-7-808-F#-minor-take-2.mid: F# minor, take 2
Wrote 808/trap-sparse-kick-7-808-F#-minor-take-3.mid: F# minor, take 3
3 808 lines over trap-sparse-kick, seed 7: 4 bars each at 145 BPM
Drums to match: musictools drums generate --preset trap-sparse-kick --seed 7
```

`bass generate` writes an 808 bass line that plays only on the kicks of a drum pattern,
so the two lock together. It doesn't read the drums' MIDI file. Instead it makes the
drums again from the options `drums generate` was given: the same `--style` or
`--preset`, `--seed`, `--bars`, `--swing` and `--rolls` give the same kicks, swing and
fills included, on the same versions of MusicTools and Python. It prints the
`drums generate` command that makes those drums, at the same tempo, so you can also start
from the bass.

- **Rhythm**: the first kick in each bar always starts a note, and `--density` sets the
  share of the other kicks that do. Each note takes its kick's velocity. A note is
  either held until the next one starts or cut short, to at most an 8th. With
  `--chords`, a held note stops at the next bar with another root, so a bar whose first
  kick comes late is silent until it.
- **Pitch**: mostly the root: the key's tonic, or with `--chords`, each bar's chord
  root. Each bar's first note is on it. Now and then a later note moves to the octave
  above, the fifth, or a scale step leading into the next root. That is most likely on
  the last note of a bar, and more so at the end of a 4-bar phrase and of the line,
  where the loop comes round. A bar's first note never moves, so the last bar of a
  phrase stays on the root if a drum fill leaves it a single kick.
- **One note at a time**: notes never overlap, since most 808 instruments glide or cut
  off when they do.

Each take is a different line over the same drums. `--count N` makes N of them, from
`--take` (1 by default), and `--take` alone makes one of them again. The file is named
after the drums, key and take, like `trap-sparse-kick-7-808-F#-minor-take-1.mid`, so it
sorts beside `trap-sparse-kick-7.mid`. So does the track inside it, even with `--out`.

| Option | Default | |
| --- | --- | --- |
| `--key KEY` | (needed) | A key with its scale, such as `"F# minor"` or `"C phrygian"` |
| `--style STYLE` or `--preset PRESET` | (one needed) | The drums to play over. With `--style`, the seed picks the preset, as it does for `drums generate`. |
| `--seed N` | a new one, printed | The drums' seed, as `drums generate` printed it |
| `--bars N` | 4 | The drums' length, 1 to 256 |
| `--swing N` | the style's | The swing given to the drums, which moves their kicks |
| `--rolls SHARE` | the style's | The rolls given to the drums, which change their timing |
| `--chords PROGRESSION` | none | Chords whose roots to follow, one a bar: see [Following chords](Melodies#following-chords) |
| `--bpm BPM` | the middle of the preset's range | The tempo stored in the file, 20 to 999 |
| `--octave N` | 0 | The octave the roots sit in, C to B, -1 to 6, numbered as in Live. Notes are written at their true pitch: in octave 0 the roots are 33 to 62 Hz, where an 808 is usually tuned, whatever the key. For an 808 sample in Simpler, see [Importing bass lines](#importing-bass-lines-into-ableton-live). |
| `--density SHARE` | the style's | The share of kicks after the first in each bar that start a note, above 0 to 1 |
| `--take N` | 1 | Which line over the drums |
| `--count N` | 1 | How many lines, 1 to 100, one for each take up from `--take` |
| `--out PATH` | the name above | A path ending in `.mid` names the file, numbered -1, -2 for several. Anything else is a folder, made if it is not there. |
| `--force` | off | Replace files already there. If one cannot be replaced, none are. |

| Style | Notes on the kicks | Held | Moves |
| --- | --- | --- | --- |
| `boom-bap` | 80% | 40%: short and punchy | Often, by fifths and steps |
| `trap` | 90% | 80% | Rarely, mostly octave jumps |
| `drill` | 85% | 90% | Often, mostly steps |
| `lofi` | 70% | 70% | Often, mostly to the fifth |
| `west-coast` | 90% | 70% | Most often of all, by octaves and steps, like a funk bass |
| `crunk` | 95% | 70% | Rarely, and then by octave jumps or to the fifth, never by step |
| `memphis` | 75% | 85%: few, long notes | Rarely, mostly octave jumps |
| `bounce` | 80% | 35%: short and punchy | Often, to the octave and the fifth |
| `electro` | 90% | 30%: staccato, like a sequenced synth bass | Often, mostly octave jumps |
| `jersey-club` | 85% | 35% | Now and then, mostly to the fifth |

With chords, a chord whose root is not in the key gets its fifth instead, or else
another of its notes the key has: VII in F# harmonic minor is E, which that scale does not
have, so the bass plays B. Slides and glides between notes are not made: they need
overlapping notes or pitch bend, and depend on how the 808 instrument is set up.

### Importing bass lines into Ableton Live

1. Make a MIDI track and load an 808 onto it. The notes are written at their true pitch,
   which suits an 808 synth preset, or Sampler with the sample's root key set to its
   pitch. Simpler plays a sample at its own pitch on C3 (MIDI 60), so for an 808 sample
   in Simpler, turn its Transpose up by 60 minus the MIDI note of the sample's pitch:
   +36 for an 808 tuned to C0 (32.7 Hz). With a sample tuned to C, generating with
   `--octave 3` instead plays it at its own pitch and up to an octave above, with
   Simpler left as it is.
2. Set the tempo to the BPM `generate` printed, the same as the drums'.
3. Drag the `.mid` file onto a clip slot beside the drums, in the same scene, or onto
   the track at the same place in Arrangement View.

If the 808 is set to glide, notes that follow each other closely may slide; turn glide
or portamento off for clean hits. If it still sits too low or too high, transpose the
clip in Live or change `--octave`.
