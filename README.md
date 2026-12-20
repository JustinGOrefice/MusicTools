# MusicTools

Command-line tools for making hip hop beats: drum pattern and melody generators that write
MIDI files you can drag into Ableton Live or any other DAW.

In early development. The drum pattern generator works
([#7](https://github.com/JustinGOrefice/MusicTools/issues/7)). The melody generator is
planned in [#13](https://github.com/JustinGOrefice/MusicTools/issues/13).

## Quick start

```bash
uv sync                       # create .venv with the project and its dev tools
uv run musictools drums generate --style trap
```

That writes a 4-bar trap pattern to a `.mid` file in the current folder and prints its
name and tempo. Drag the file onto a Drum Rack in Ableton Live (see
[Importing into Ableton Live](#importing-into-ableton-live)).

## Drum patterns

```bash
uv run musictools drums list                    # every preset, with its style and tempo
uv run musictools drums list --style lofi       # the presets of one style
uv run musictools drums show trap-open-hat      # a preset in step notation
uv run musictools drums generate --style trap --bars 8 --seed 7
uv run musictools drums generate --preset boom-bap-classic --swing 62 --out bap.mid
```

`generate` starts from a preset and plays it with its style's feel. It loops the preset
to the length you ask for and varies the last bar of every 4 with a fill. Then, as the
style calls for, it varies the velocities, rolls the hats, swings, and loosens the timing.
The seed decides every random choice, so the same seed and options always give the same
file. Without `--seed`, a new seed is chosen and printed. The file is named after the
preset and seed, like `trap-open-hat-7.mid`, and so is the track inside it, even with
`--out`, so you can always make it again.

| Option | Default | |
| --- | --- | --- |
| `--style STYLE` or `--preset NAME` | (one is needed) | With `--style`, the seed picks one of the style's presets |
| `--bars N` | 4 | 1 to 256 |
| `--bpm BPM` | the middle of the preset's range | The tempo stored in the file, 20 to 999 |
| `--swing PERCENT` | the style's | Swing on 16ths: 50 is straight, 66 a triplet feel, 75 the most |
| `--rolls SHARE` | the style's | How many closed hats become rolls, 0 to 1 |
| `--seed N` | a new one, printed | Any whole number from 0 |
| `--drum-map FILE` | General MIDI | A [custom drum map](#custom-drum-maps) for your kit |
| `--out PATH` | `PRESET-SEED.mid` | A file, or a folder to put the default name in |
| `--split` | off | A file per drum, like `bap-kick.mid` and `bap-snare.mid`, for separate tracks. Closed and open hats share a file, so a kit that cuts the open hat off with the closed one still does. |
| `--force` | off | Replace files already there. Without it, nothing is overwritten. |

### Styles

| Style | Tempo | Feel |
| --- | --- | --- |
| `boom-bap` | 85-95 BPM | Swung 16ths (58%), a little loose |
| `trap` | 130-160 BPM, counted in half time | Straight and tight, with hat rolls |
| `drill` | 140-150 BPM, counted in half time | US drill, as in Chicago and New York: snare on 3 like trap, offbeat kicks, gaps in the hats and fewer rolls |
| `lofi` | 70-90 BPM | Swung harder (62%), softer and looser |

Half time means the backbeat lands on beat 3 rather than 2 and 4, so a trap beat at 140
BPM feels like 70.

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
| | | | `high-tom` | 50 (D2) |

### Custom drum maps

If your kit puts its drums on other notes, write a drum map: a TOML file with one
`drum = note` line per drum. A note is a MIDI number (0 to 127) or a name in Live's
octave numbering, where middle C is C3.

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

## Development

```bash
uv run pre-commit install     # once per clone: hooks run on commit and push
uv run pre-commit run --all-files

uv run ruff check --fix && uv run ruff format
uv run mypy
uv run pytest                 # fails below 80% coverage
```

Every check runs again in CI. `main` is protected: changes go through a pull request, the
checks must pass, and pull requests are squash-merged. Dependabot opens weekly pull
requests. Minor and patch updates merge themselves once CI passes; majors wait for review,
and so do updates to actions.

Claude reviews each pull request ([claude-review.yml](.github/workflows/claude-review.yml)).
It comments inline on each problem it finds, or approves the pull request if it finds
none. Merging needs that approval and every review thread resolved. Each push starts a
new review, and the approval has to come after the last push. GitHub keeps an earlier
approval when a push leaves the pull request's diff as it was, such as merging `main`
into the branch, so the ruleset asks for the last push to be approved as well. Claude
skips drafts, Dependabot's pull requests and any pull request that changes the workflow
file, because the action runs only the copy on `main`.

## Layout

```
src/musictools/     the package
tests/              pytest tests
scripts/            maintenance scripts
.github/            CI workflows, Dependabot, issue and PR templates, rulesets
```

## License

[MIT](LICENSE)
