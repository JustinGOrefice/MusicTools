# Drum patterns

Drum generation starts with a named preset, then applies a style's feel: swing, velocity
changes, timing looseness, hat rolls, and (except for Jersey club) fills on the last bar
of each four-bar group.

## Find and inspect presets

```bash
uv run musictools drums list
uv run musictools drums list --style lofi
uv run musictools drums show trap-open-hat
```

`list` shows each preset's style, tempo range, and description. `show` prints its written
pattern before feel is applied. In that notation, each character is one 16th note: `x` is
a hit, `X` an accent, `o` a ghost note, and `.` a rest. `|` separates beats and `||`
separates bars.

## Generate a loop

```bash
uv run musictools drums generate --style boom-bap --bars 8 --seed 12
uv run musictools drums generate --preset boom-bap-classic --swing 62 --out loops/bap.mid
```

Choose either `--style` or `--preset`. With a style, the seed chooses one of that style's
presets. The seed also determines variations, so keep it with the printed preset and
options when you want to reproduce a loop. `--bars` accepts 1–256; only each fourth bar
gets the normal fill. `--split` writes separate MIDI files per drum (closed and open hats
stay together so choke behavior is preserved).

Swing is measured on 16ths: 50 is straight, 66 is a triplet-like feel, and larger values
push the offbeat later. `--rolls` controls the share of eligible closed hats that become
rolls. Defaults come from the style; change them when you want a different pocket, but
reuse the same settings for a matching bass line.

## Match a drum kit

MusicTools defaults to General MIDI. If a kit uses different notes, create a TOML map with
one instrument-to-note entry per drum the pattern can play:

```toml
kick = "C2"
snare = "D2"
clap = "D#2"
rim = "C#2"
hat = 54
open-hat = "A#2"
```

Then pass it to generation:

```bash
uv run musictools drums generate --style boom-bap --drum-map my-kit.toml
```

Notes can be MIDI numbers from 0–127 or note names using Ableton Live's octave naming,
where middle C is C3. A custom map has no General MIDI fallback: include every drum the
selected pattern or a generated fill may use. The command names any missing drum and
writes no file.

See the README's [custom drum maps](https://github.com/JustinGOrefice/MusicTools#custom-drum-maps)
and [Ableton Live guide](https://github.com/JustinGOrefice/MusicTools#importing-into-ableton-live)
for the full mapping table.
