# Melodies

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

The seed decides every random choice, so the same seed and options give the same file, on
the [same versions](Getting-Started#install-and-generate) of MusicTools and Python.
Without `--seed`, a new seed is chosen and printed. The file is named after the key, style
and seed, like `F#-minor-trap-7.mid`, and so is the track inside it, even with `--out`.
The name is enough to make the melody again: `--key "F# minor" --style trap --seed 7`,
with the same `--bars`, `--octave`, `--density` and `--chords`. That holds even when the
style chose the scale from a tonic alone.

| Option | Default | |
| --- | --- | --- |
| `--key KEY` | (needed) | A key such as `"F# minor"`, `"C phrygian"` or `Bbm`. With `--style`, a tonic alone, like `F#`, lets the seed choose one of the style's scales. |
| `--style STYLE` | none | `boom-bap`, `trap`, `drill`, `lofi`, `west-coast`, `crunk`, `memphis`, `bounce`, `electro` or `jersey-club`: the register, rhythm, forms and feel |
| `--chords PROGRESSION` | none | Chords to follow, one a bar, such as `"i VI III VII"` or `"F#m D A E"`: see [Following chords](#following-chords) |
| `--bars N` | 4 | 4 or 8 |
| `--bpm BPM` | the style's, or 90 | The tempo stored in the file, 20 to 999 |
| `--octave N` | the style's | Where the range starts: the tonic in this octave, -2 to 7, numbered as in Live, where middle C is C3. Octave 7 works with every tonic in `memphis`, but only C to E in `drill`, and C to G in the other styles or none. Variations can go up to an octave past the range. |
| `--density SHARE` | the style's | The share of the rhythm's grid steps open to notes that start one, above 0 to 1. In `jersey-club`, 6 of the 16 steps in a bar are open. |
| `--seed N` | a new one, printed | Any whole number from 0 |
| `--count N` | 1 | How many melodies, 1 to 100: see [Several at once](#several-at-once) |
| `--out PATH` | `KEY-STYLE-SEED.mid` | A path ending in `.mid` names the file. Anything else is a folder, made if it is not there, that the melodies go in under their names. |
| `--force` | off | Replace files already there. If one cannot be replaced, none are. Without it, nothing is overwritten. |

### Several at once

`--count N` makes N melodies, one for each seed counting up from `--seed`, or from a seed
chosen and printed. Each gets its own line with its key, form and seed, so you can make a
favourite again on its own, or try it with other options. The same `--seed`, `--count`
and other options make the same set, on the same versions of MusicTools and Python.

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
