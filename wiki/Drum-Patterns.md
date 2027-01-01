# Drum patterns

```bash
uv run musictools drums list                    # every preset, with its style and tempo
uv run musictools drums list --style lofi       # the presets of one style
uv run musictools drums show trap-open-hat      # a preset in step notation
uv run musictools drums generate --style trap --bars 8 --seed 7
uv run musictools drums generate --preset boom-bap-classic --swing 62 --out bap.mid
```

`generate` starts from a preset and plays it with its style's feel. It loops the preset
to the length you ask for and, in every style but Jersey club, varies the last bar of
every 4 with a fill. Then, as the
style calls for, it varies the velocities, rolls the hats, swings, and loosens the timing.
The seed decides every random choice, so the same seed and options give the same file, on
the [same versions](Getting-Started#install-and-generate) of MusicTools and Python.
Without `--seed`, a new seed is chosen and printed. The file is named after the preset and
seed, like `PRESET-SEED.mid`, and so is the track inside it, even with `--out`, so you can
make it again with the same options.

| Option | Default | |
| --- | --- | --- |
| `--style STYLE` or `--preset NAME` | (one is needed) | With `--style`, the seed picks one of the style's presets |
| `--bars N` | 4 | 1 to 256 |
| `--bpm BPM` | the middle of the preset's range | The tempo stored in the file, 20 to 999 |
| `--swing PERCENT` | the style's | Swing on 16ths: 50 is straight, 66 a triplet feel, 75 the most |
| `--rolls SHARE` | the style's | How many closed hats become rolls, 0 to 1 |
| `--seed N` | a new one, printed | Any whole number from 0 |
| `--drum-map FILE` | General MIDI | A [custom drum map](#custom-drum-maps) for your kit |
| `--out PATH` | `PRESET-SEED.mid` | A path ending in `.mid` names the file. Anything else is a folder, made if it is not there, that the file goes in under its default name. |
| `--split` | off | A file per drum, like `bap-kick.mid` and `bap-snare.mid`, for separate tracks. Closed and open hats share a file, so a kit that cuts the open hat off with the closed one still does. |
| `--force` | off | Replace files already there. If one cannot be replaced, none are. Without it, nothing is overwritten. |

### Styles

| Style | Tempo | Feel |
| --- | --- | --- |
| `boom-bap` | 85-95 BPM | Swung 16ths (58%), a little loose |
| `trap` | 130-160 BPM, counted in half time | Straight and tight, with hat rolls |
| `drill` | 140-150 BPM, counted in half time | US drill, as in Chicago and New York: snare on 3 like trap, offbeat kicks, gaps in the hats and fewer rolls |
| `lofi` | 70-90 BPM | Swung harder (62%), softer and looser |
| `west-coast` | 90-100 BPM | G-funk: lightly swung (56%) and a little loose, a clap on 2 and 4, open hats, tambourine and shaker |
| `crunk` | 72-105 BPM | Straight and tight: 808 claps on 2 and 4, two or three booming kicks, busy hats and a few rolls |
| `memphis` | 120-160 BPM, counted in half time | Memphis rap and phonk: lightly swung (54%), snare on 3, a sparse kick, fast hats and cowbell |
| `bounce` | 95-110 BPM | New Orleans bounce: nearly straight (54%), a busy kick, claps on every 8th, cowbell and snare rolls |
| `electro` | 100-130 BPM | Electro and old-school 808: machine-straight, every hit normal or accented, cowbell and toms |
| `jersey-club` | 130-150 BPM | Five kicks in every bar, on 1, 2, 3, the a of 3 and the and of 4; straight, and no fills, which could drop three of them |

Half time means the backbeat lands on beat 3 rather than 2 and 4, so a trap beat at 140
BPM feels like 70.

Every style but Jersey club varies the last bar of every 4 with a fill, and every preset
is meant to be checked by ear against tracks in its style.

### Step notation

`show` prints a preset as it is written, before any feel is applied: a row per drum, a
character per 16th.

```
kick      x..x|....|..x.|....||x...|..x.|....|x...
snare     ....|....|x...|....||....|....|x...|....
hat       x.x.|x.x.|x.x.|x.x.||x.x.|x.x.|x.x.|x...
open-hat  ....|....|....|....||....|....|....|..x.
```

`x` is a hit, `X` an accent, `o` a ghost note and `.` a rest. `|` separates beats and
`||` separates bars.

### Importing into Ableton Live

1. Make a MIDI track and load a drum kit onto it: in the browser, open Drums and drag a
   kit (any preset whose name starts with "Kit") onto the track. An empty Drum Rack plays
   nothing.
2. Set the set's tempo to the BPM `generate` printed. Live plays a clip dropped into an
   existing set at the set's tempo, not the one stored in the file.
3. Drag the `.mid` file from your file browser onto a clip slot in Session View, or onto
   the track in Arrangement View.

With `--split`, make a track per file, load a kit on each, and drop each file on its own
track.

Stock Live kits follow General MIDI, which is what `generate` uses unless told otherwise.
The kick is on C1, the snare on D1 and the closed hat on F#1 (Live calls middle C "C3").

| Drum | Note | | Drum | Note |
| --- | --- | --- | --- | --- |
| `kick` | 36 (C1) | | `perc` | 40 (E1) |
| `rim` | 37 (C#1) | | `low-tom` | 45 (A1) |
| `snare` | 38 (D1) | | `open-hat` | 46 (A#1) |
| `clap` | 39 (D#1) | | `mid-tom` | 48 (C2) |
| `hat` | 42 (F#1) | | `crash` | 49 (C#2) |
| `tambourine` | 54 (F#2) | | `high-tom` | 50 (D2) |
| `cowbell` | 56 (G#2) | | `shaker` | 70 (A#3), maracas |

Tambourine, cowbell and shaker are at their General MIDI notes, past the 16 pads a Drum
Rack shows at first (C1 to D#2), so a stock kit plays nothing for them. When a pattern
uses one, `generate` says so. Drop a sample on that note's pad (move the Drum Rack's pad
overview up to show it), or map the drum to a pad your kit has with a
[custom drum map](#custom-drum-maps). `jersey-club-squeak` plays its squeak on `perc`,
E1: put a squeak or a vocal chop on that pad.

### Custom drum maps

If your kit puts its drums on other notes, write a drum map: a TOML file with one
`drum = note` line per drum. A note is a MIDI number (0 to 127) or a name in Live's
octave numbering, where middle C is C3. Save the file as UTF-8 text.

```toml
# my-kit.toml
kick = "C2"
snare = "D2"
clap = "D#2"
rim = "C#2"
hat = 54
open-hat = "A#2"
```

```bash
uv run musictools drums generate --style boom-bap --drum-map my-kit.toml
```

A map has no fallback to General MIDI, so it needs a note for every drum the pattern
plays. That includes the open hat a fill can add, even to a preset without one. If a drum
is missing, `generate` names it and writes nothing.
