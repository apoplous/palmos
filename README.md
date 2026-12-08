# Palmos

A step sequencer and sampler for REAPER (JSFX), built for trap beats. It works like the FL Studio channel rack and adds rolls, triplets, 808 glides, per-channel effects, song mode and a pattern library.

🇬🇷 [Ελληνικά](README.el.md)

![Palmos v0.8.0](media/palmos-v0.8.0-screen.png)

Current version: **v0.8.1** · [apoplous.tech](https://apoplous.tech)

## Files

| File | What it is |
|---|---|
| `Palmos.jsfx` | The plugin |
| `Palmos_Helper.lua` | REAPER script: MIDI export to the timeline, and a pattern library on disk shared by all projects |
| `test/` | An EEL2 interpreter in Python and the tests for every version |
| `test/fixtures/` | Older versions, used to test that old projects still load |
| `media/` | Screenshots and audio examples |
| `standalone/` | Work in progress: a portable Windows program that runs Palmos without REAPER |

## Installation

1. In REAPER: **Options > Show REAPER resource path in explorer/finder**.
2. Copy `Palmos.jsfx` into the **Effects** folder.
3. Add the FX **JS: Palmos Step Sequencer** to a track (press F5 in the FX list if it does not show).
4. Optional, for MIDI export and a shared pattern library: copy `Palmos_Helper.lua` into the **Scripts** folder, load it with **Actions > New action > Load ReaScript**, and run it once per session.

Released files carry the version in their name (e.g. `Palmos_v0.8.0.jsfx`). In this repository the file names stay the same and each version is its own commit.

## Features

- Steps with rolls of any density, spans, triplets and any tuplet. Velocity, pitch, filter and pan for every hit.
- Sampler channels (your own files or 20 built-in synthesized sounds) and MIDI out channels for external instruments.
- 808 slides and glides, key / scale lock, round robin, per-step decay and start.
- Per channel: 6-band EQ, drive, compressor with sidechain, humanize. Shared plate reverb and delay.
- Patterns A–H, song mode, fills, grooves, polymeter.
- RANDOM BEAT, factory patterns and your own pattern library.
- Undo / redo, MIDI export to the timeline, built-in help and tooltips.

## Tests

The tests run the plugin in an EEL2 interpreter written in Python (`test/eel.py`), without REAPER. They need Python 3 with `numpy`, `Pillow` and `lupa` (for the Lua script).

```
cd test
python3 static_check.py ../Palmos.jsfx
python3 t_v08_undo.py
```

`static_check.py` looks for mistakes REAPER does not forgive: names that differ only in case, functions used before they are defined, `<<` / `>>`, and so on. Each `t_*.py` prints `PASS` / `FAIL` per check and ends with `FAILS: none` when everything passed.

## Versions

| Version | Added |
|---|---|
| v0.8.1 | In Palmos Standalone: tempo and meter are always Palmos' own (no PROJECT / OWN switches). No change in REAPER |
| v0.8.0 | Undo / redo, factory patterns and pattern library, 20 built-in sounds, Palmos_Helper (replaces Palmos_MIDI_Export). Fix: the built-in 808s play C |
| v0.7.0 | Song mode, FILL, grooves, key / scale lock, round robin, per-step decay / start |
| v0.6.0 | EQ, drive, compressor, humanize, reverb, delay, RANDOM BEAT |
| v0.5.0 | User guide, TIPS, MIDI export |

© apoplous.tech. Private repository, all rights reserved.
