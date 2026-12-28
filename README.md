# MusicTools

Command-line tools for making hip hop beats: drum pattern, melody and 808 bass line
generators that write MIDI files you can drag into Ableton Live or any other DAW.

In early development. The drum pattern, melody and 808 bass line generators work.

For focused guides and development notes, see the [MusicTools wiki](https://github.com/JustinGOrefice/MusicTools/wiki).

## Quick start

```bash
uv sync                       # create .venv with the project and its dev tools
uv run musictools drums generate --style trap
uv run musictools melody generate --key "F# minor" --style trap
uv run musictools bass generate --key "F# minor" --preset trap-sparse-kick --seed 7
```

The first command writes a 4-bar trap pattern to a `.mid` file in the current folder and
prints its name, tempo and seed. Drag the file onto a Drum Rack in Ableton Live (see
[Importing into Ableton Live](#importing-into-ableton-live)). The second writes a 4-bar
trap melody in F# minor to go over it (see
[Importing melodies into Ableton Live](#importing-melodies-into-ableton-live)). The third
writes an 808 bass line on the kicks of the drums that `trap-sparse-kick` and seed 7 make:
give it the preset and seed the first command printed (see
[808 bass lines](#808-bass-lines)).

## Drum patterns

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
| `--out PATH` | `PRESET-SEED.mid` | A path ending in `.mid` names the file. Anything else is a folder, made if it is not there, that the file goes in under its default name. |
| `--split` | off | A file per drum, like `bap-kick.mid` and `bap-snare.mid`, for separate tracks. Closed and open hats share a file, so a kit that cuts the open hat off with the closed one still does. |
| `--force` | off | Replace files already there. Without it, nothing is overwritten. |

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

## Melodies

```bash
uv run musictools melody scales                 # the scales, and the styles that use each
uv run musictools melody generate --key "F# minor" --style trap
uv run musictools melody generate --key F# --style drill --bars 8 --seed 7
uv run musictools melody generate --key "F# minor" --style trap --chords "i VI III VII"
uv run musictools melody generate --key "C phrygian" --count 5 --out ideas/
```

`generate` makes a short motif in the key and builds it into a 4 or 8 bar loop of four
sections, such as the motif three times and then a new ending. Every melody plays one
note at a time, in 4/4, and comes to rest on the key's tonic or fifth. With `--style`, it
takes the style's register, rhythm and feel, so it sits over a beat of the same style.
Without one, it moves in 16ths and is played straight.

The seed decides every random choice, so the same seed and options always give the same
file. Without `--seed`, a new seed is chosen and printed. The file is named after the key,
style and seed, like `F#-minor-trap-7.mid`, and so is the track inside it, even with
`--out`. The name is enough to make the melody again: `--key "F# minor" --style trap
--seed 7`, with the same `--bars`, `--octave`, `--density` and `--chords`. That holds
even when the style chose the scale from a tonic alone.

| Option | Default | |
| --- | --- | --- |
| `--key KEY` | (needed) | A key such as `"F# minor"`, `"C phrygian"` or `Bbm`. With `--style`, a tonic alone, like `F#`, lets the seed choose one of the style's scales. |
| `--style STYLE` | none | `boom-bap`, `trap`, `drill`, `lofi`, `west-coast`, `crunk`, `memphis`, `bounce`, `electro` or `jersey-club`: the register, rhythm, forms and feel |
| `--chords PROGRESSION` | none | Chords to follow, one a bar, such as `"i VI III VII"` or `"F#m D A E"`: see [Following chords](#following-chords) |
| `--bars N` | 4 | 4 or 8 |
| `--bpm BPM` | the style's, or 90 | The tempo stored in the file, 20 to 999 |
| `--octave N` | the style's | Where the range starts: the tonic in this octave, -2 to 8, numbered as in Live, where middle C is C3. Variations can go up to an octave past the range. |
| `--density SHARE` | the style's | The share of the rhythm's grid steps open to notes that start one, above 0 to 1. In `jersey-club`, 6 of the 16 steps in a bar are open. |
| `--seed N` | a new one, printed | Any whole number from 0 |
| `--count N` | 1 | How many melodies, 1 to 100: see [Several at once](#several-at-once) |
| `--out PATH` | `KEY-STYLE-SEED.mid` | A path ending in `.mid` names the file. Anything else is a folder, made if it is not there, that the melodies go in under their names. |
| `--force` | off | Replace files already there. Without it, nothing is overwritten. |

### Several at once

`--count N` makes N melodies, one for each seed counting up from `--seed`, or from a seed
chosen and printed. Each gets its own line with its key, form and seed, so you can make a
favourite again on its own, or try it with other options. The same `--seed` and `--count`
make the same set every time.

```
$ uv run musictools melody generate --key "C phrygian" --count 5 --out ideas/ --seed 120
Wrote ideas/C-phrygian-120.mid: C phrygian, form AAAB, seed 120
Wrote ideas/C-phrygian-121.mid: C phrygian, form AAAB, seed 121
Wrote ideas/C-phrygian-122.mid: C phrygian, form AA'AA'', seed 122
Wrote ideas/C-phrygian-123.mid: C phrygian, form ABAB, seed 123
Wrote ideas/C-phrygian-124.mid: C phrygian, form AA'AA'', seed 124
5 melodies: 4 bars each at 90 BPM
```

With `--out` naming a file, the files are numbered instead: `--out take.mid --count 3`
writes `take-1.mid` to `take-3.mid`. Their tracks still carry the names that make them
again. If any of the files is already there, none is written without `--force`.

### Melody styles

Melodies come in every drum style: boom bap, trap, drill, lo-fi, West Coast, crunk,
Memphis, bounce, electro and Jersey club.

| Style | Scales a tonic chooses from | Register | Rhythm | Feel |
| --- | --- | --- | --- | --- |
| `boom-bap` | Dorian, minor pentatonic | Mid: the tonic in octave 3 | 16ths, about 6 notes a bar, mostly steps | Swung 16ths (58%) like the drums, a little loose |
| `trap` | harmonic minor, Phrygian | High: octave 4 | Half time, like the drums: 8ths, about 3 or 4 notes a bar, many repeated and short | Straight |
| `drill` | minor, harmonic minor | Mid, over a tenth | Half time: quarter-note triplets, about 3 notes a bar, leaps of up to an octave | Straight |
| `lofi` | Dorian, major | Mid | Unhurried 8ths, about 3 or 4 notes a bar, held, moving through the chord | Loose like the drums |
| `west-coast` | minor pentatonic, Dorian | High: octave 4 | G-funk's lead: 8ths, about 2 or 3 notes a bar, each held into the next, even over the bar line, but for a rest now and then | A little loose, like the drums |
| `crunk` | minor, harmonic minor | Mid: the tonic in octave 3 | A riff on 16ths, about 4 notes a bar, many short or repeated, in the same rhythm every bar but for a turnaround or a variation or two | Straight, like the drums |
| `memphis` | Phrygian, minor | Mid: octave 3, from the tonic up to the minor sixth; further over `--chords` | Half time: 8ths, about 3 notes a bar, short and often repeated; one riff three times, then with a new ending | Swung with the drums (54%), which moves only 16ths: notes start on straight 8ths |
| `bounce` | minor pentatonic, minor | High: octave 4 | A looping bell arpeggio: 8ths, about 6 notes a bar, short, running up and down through the chord | Straight: the drums' light swing moves only 16ths |
| `electro` | minor, Phrygian | Mid: the tonic in octave 3 | A sequenced riff: 16ths in full time, about 8 notes a bar, any step as likely as the beat, nearly every note cut short | Straight and on the grid, like the drums |
| `jersey-club` | minor, minor pentatonic | Mid: the tonic in octave 3 | Full time: 16ths, about 4 short stabs a bar, starting with the first four of the five kicks or an 8th after the first two, many repeated | Straight, like the drums |
| (none) | the key's own | Mid | 16ths, about 6 notes a bar, mostly steps | Straight |

The seed also picks one of the style's forms, the order its four sections play in:

| Form | Plays | Styles |
| --- | --- | --- |
| `AAAB` | The motif three times, then a new ending | boom bap, trap, drill, crunk, Memphis, bounce, electro, Jersey club |
| `ABAB` | The motif and a new ending, twice | boom bap, drill, lo-fi, West Coast, bounce, Jersey club |
| `AA'AA''` | The motif, a variation, the motif, another variation | trap, lo-fi, West Coast, crunk, electro |

A variation moves the motif up or down a scale step or two, or an octave, or leaves a
note out or adds one. A melody in no style can have any form.

A West Coast melody is legato, like a G-funk lead: a note runs on until the next one
starts, even over the end of its section, a bar in a 4-bar melody or two in an 8-bar
one. In the other styles, a note stops there, and the next section can start with a
rest. A West Coast lead still rests now and then: where a variation leaves a note out,
and where a B section's new ending starts a little after the half it keeps, as the lead
answers itself. With `--chords`, a note is held over into the next section only where
one note fits the chords it then sounds over on beats 1 and 3; otherwise it stops at the
section's end. Inside a section, a note can be held over a bar line into a chord it
doesn't fit, as in every style.

A crunk melody is a riff: each bar of its motif plays the same rhythm. In an 8-bar
melody, whose sections are two bars long, the second bar answers the first in its
rhythm, mostly on other notes, and at least six of the eight bars play the first bar's
rhythm: the new ending changes one bar, and each variation one at most. In the other
styles, the two bars of a section each have a rhythm of their own. A 4-bar melody's
sections are a bar long, so there it makes no difference.

A Jersey club melody plays with the kicks. Its stabs start only with the first four of
the five, on 1, 2, 3 and the a of 3, or on the and of 1 or the and of 2, the only places
between the kicks an 8th clear of them. So no stab lands a 16th from a kick, where it
would sound like a flam, and the and of 4 is left to the kick and the 808. About two
thirds of the stabs start with a kick. `--density` counts only those six 16ths in each
bar, so the style's 0.7 starts about 4 notes a bar.

### Keys and scales

```
$ uv run musictools melody scales
SCALE             IN C               STYLES
major             C D E F G A B      lofi
minor             C D Eb F G Ab Bb   drill, crunk, memphis, bounce, electro, jersey-club
harmonic minor    C D Eb F G Ab B    trap, drill, crunk
dorian            C D Eb F G A Bb    boom-bap, lofi, west-coast
phrygian          C Db Eb F G Ab Bb  trap, memphis, electro
minor pentatonic  C Eb F G Bb        boom-bap, west-coast, bounce, jersey-club
major pentatonic  C D E G A
blues             C Eb F Gb G Bb
```

A key is a tonic and one of these scales, in any case, with dashes or spaces:
`"F# minor"`, `"bb harmonic-minor"`. The tonic is a letter, with `#` or `b` if needed,
though not Cb, E#, Fb or B#. Minor is natural minor, and `min`, `aeolian` and `natural minor` mean it too, as
`maj` and `ionian` mean major. Straight after the tonic, `m` means minor and `M` major, as
in `Bbm` and `CM`.

### Following chords

```
$ uv run musictools melody generate --key "F# minor" --style trap --chords "i VI III VII" --seed 1
Wrote F#-minor-trap-1.mid: F# minor over F#m D A E, form AAAB, seed 1
trap melody: 4 bars at 145 BPM
```

`--chords` gives the melody a progression to follow, one chord a bar. A note sounding on
beat 1 or 3 of a bar is one of that bar's chord, and the notes between use the rest of
the scale. A note held from one chord into the next takes a note they share, if they
share one. The melody ends on the root or fifth of the last bar's chord, instead of the
key's tonic or fifth. A progression shorter than the melody starts again: `"i iv"` over
4 bars plays i, iv, i, iv, and `"i VI III"` plays i, VI, III, i. For more than 4 chords,
use `--bars 8`.

Write the chords apart by spaces, commas, bars or dashes, as Roman numerals, chord names
or a mix of the two:

- **Numerals** name chords on the degrees of the key. Upper case is a major chord and
  lower case minor, as in `i VI III VII`. After the numeral, `°` (or `o`) makes it
  diminished, `+` augmented, `7` a seventh (dominant after upper case, minor after lower
  case), and `maj7`, `ø7`, `°7`, `sus2` and `sus4` the rest. A `b` or `#` in front moves
  the root a semitone, as in `bII` or `#vii°7`.
- **Chord names** are a root, then nothing for major, or `m`, `7`, `maj7`, `m7`, `dim`,
  `dim7`, `m7b5`, `aug`, `sus2` or `sus4`: `F#m D A E`, `Cm7 Fm7 Bb7`.

Numerals count up the major scale in a major key and the natural minor scale in a minor
one, whatever the key's scale: `VI` is D in F# minor, harmonic minor and Phrygian alike.
In a minor key, `bIII`, `bVI` and `bVII` are the same as `III`, `VI` and `VII`, so
`i bVI bIII bVII` works too. With a tonic alone, numerals are read in the scale the seed
picks: `--key F# --style lofi --chords "i VI III VII"` has D under Dorian, but D# under
major. Give the whole key, such as `"F# minor"`, to fix the chords.

The melody stays in its key, so over a chord with notes outside it, such as E7 in A
minor, it plays the chord's notes that the key has. A chord with none of them, like Bb
in F# minor pentatonic, is refused. The notes between beats 1 and 3 can clash with a
chord from outside the key.

### Importing melodies into Ableton Live

1. Make a MIDI track and load an instrument onto it: in the browser, open Sounds and drag
   a preset onto the track, such as one from Piano & Keys or Mallets.
2. Set the set's tempo to the BPM `generate` printed, as for drums.
3. Drag the `.mid` file onto a clip slot in Session View, or onto the track in
   Arrangement View.

To hear a melody over a beat, give the drums the same style and length:
`drums generate --style trap` and `melody generate --key F# --style trap` both make 4
bars at 145 BPM. A melody is written on MIDI channel 1. Its range starts at the tonic in
octave 3 in Live's numbering, or octave 4 for trap, West Coast and bounce; use
`--octave` to move it, or transpose the clip in Live.

For a G-funk lead, play a West Coast melody on a mono synth, such as a preset from Synth
Lead, with glide (portamento) on and set to slide between every note. Glide set to legato
or fingered slides only between notes that overlap, and a melody's notes never do: each
runs into the next, end to start. The slides come from the instrument: the MIDI file has
none.

For a crunk riff, play a crunk melody on a loud, bright synth lead in mono, such as a
detuned saw preset from Synth Lead, with a short release. The notes' lengths then decide
which notes stab and which ring on.

An electro riff's notes are short, as a step sequencer's gate makes them: about half last
a 32nd note, 65 ms at the style's 115 BPM. Play it on a synth with a fast attack, such as
a pluck or a short lead. On a pad with a slow attack, the shortest notes may barely sound.

Four in five notes of a Jersey club melody stop before the next one starts, and about
half last a 16th or less, so play it on a short sound, such as a pluck, a stab or a vocal
chop in Simpler. A long release can smear the kicks.

## 808 bass lines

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
fills included. It prints the `drums generate` command that makes those drums, at the
same tempo, so you can also start from the bass.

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
| `--chords PROGRESSION` | none | Chords whose roots to follow, one a bar: see [Following chords](#following-chords) |
| `--bpm BPM` | the middle of the preset's range | The tempo stored in the file, 20 to 999 |
| `--octave N` | 0 | The octave the roots sit in, C to B, -1 to 6, numbered as in Live. Notes are written at their true pitch: in octave 0 the roots are 33 to 62 Hz, where an 808 is usually tuned, whatever the key. For an 808 sample in Simpler, see [Importing bass lines](#importing-bass-lines-into-ableton-live). |
| `--density SHARE` | the style's | The share of kicks after the first in each bar that start a note, above 0 to 1 |
| `--take N` | 1 | Which line over the drums |
| `--count N` | 1 | How many lines, 1 to 100, one for each take up from `--take` |
| `--out PATH` | the name above | A path ending in `.mid` names the file, numbered -1, -2 for several. Anything else is a folder, made if it is not there. |
| `--force` | off | Replace files already there |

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
