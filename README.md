# Palmos

A step sequencer and sampler for REAPER (JSFX), built for trap beats. It works like the FL Studio channel rack and adds rolls, triplets, 808 glides, per-channel effects, song mode and a pattern library.

🇬🇷 [Ελληνικά](README.el.md)

![Palmos v0.9.0](media/palmos-v0.9.0-screen.png)

Palmos is designed, directed and tested by apoplous, and written with the help of AI.

Current version: **v0.9.0** · [apoplous.tech](https://apoplous.tech) · free software (GPL-3.0-or-later)

## Download and install

**Direct downloads (v0.8.1):** [Palmos_v0.8.1.jsfx](https://github.com/apoplous/palmos/releases/download/palmos-0.8.1-standalone-0.1.1/Palmos_v0.8.1.jsfx) · [Palmos_Helper_v0.4.0.lua](https://github.com/apoplous/palmos/releases/download/palmos-0.8.1-standalone-0.1.1/Palmos_Helper_v0.4.0.lua) (optional) · [Palmos_Standalone_v0.1.1.exe](https://github.com/apoplous/palmos/releases/download/palmos-0.8.1-standalone-0.1.1/Palmos_Standalone_v0.1.1.exe) (Windows, runs without REAPER, see [standalone/](standalone/)) · older versions: [Releases](../../releases)

### In REAPER with ReaPack (recommended: one-click install and updates)

1. If you don't have it yet, install [ReaPack](https://reapack.com).
2. **Extensions > ReaPack > Import repositories...**, paste this address and click OK:
   ```
   https://github.com/apoplous/palmos/raw/main/index.xml
   ```
3. **Extensions > ReaPack > Browse packages**, search for `Palmos`, right-click **Palmos - step sequencer and sampler** (and, if you want MIDI export and the shared pattern library, **Palmos Helper**) > **Install**, then **Apply**.
4. Add the FX **JS: Palmos Step Sequencer** to a track. The helper is in the Action list as **Script: Palmos_Helper.lua**; run it once per session.

New versions then arrive with **Extensions > ReaPack > Synchronize packages**.

### In REAPER by hand

1. **Options > Show REAPER resource path in explorer/finder**.
2. Copy the `.jsfx` file into the **Effects** folder.
3. Add the FX **JS: Palmos Step Sequencer** to a track (press F5 in the FX list if it does not show).
4. Optional, for MIDI export and a shared pattern library: copy the `.lua` file into the **Scripts** folder, load it with **Actions > New action > Load ReaScript**, and run it once per session.

### Running Palmos Standalone on Windows

The exe is not code-signed yet (see [Code signing policy](#code-signing-policy)), so Windows may warn before the first start:

- **"Windows protected your PC"** (SmartScreen): click **More info**, then **Run anyway**. This is asked once.
- **"Smart App Control blocked an app"**: this Windows 11 feature blocks every unsigned program and has no per-app exception. Use Palmos in REAPER instead, or wait for a signed release.

To check that your download is the file built by this repository, compare its SHA-256 with the `sha256:` value shown next to the file on the Releases page. In PowerShell:

```powershell
Get-FileHash .\Palmos_Standalone_v0.1.1.exe -Algorithm SHA256
```

## Files

| File | What it is |
|---|---|
| `Palmos.jsfx` | The plugin |
| `Palmos_Helper.lua` | REAPER script: MIDI export to the timeline, and a pattern library on disk shared by all projects |
| `test/` | An EEL2 interpreter in Python and the tests for every version |
| `test/fixtures/` | Older versions, used to test that old projects still load |
| `media/` | Screenshots and audio examples |
| `standalone/` | Palmos Standalone: a portable Windows program that runs Palmos without REAPER |

Released files carry the version in their name (e.g. `Palmos_v0.9.0.jsfx`). In this repository the file names stay the same and each version is its own commit.

## Features

- Steps with rolls of any density, spans, triplets and any tuplet. Velocity, pitch, filter and pan for every hit.
- Sampler channels (your own files or 20 built-in synthesized sounds) and MIDI out channels for external instruments.
- 808 slides and glides, key / scale lock, round robin, per-step decay and start.
- Per channel: 6-band EQ, drive, compressor with sidechain, humanize. Shared plate reverb and delay.
- Patterns A–H, song mode, fills, grooves, polymeter.
- RANDOM BEAT, factory patterns and your own pattern library.
- Fine tuning in cents, a metronome, recording from a MIDI keyboard: one key per channel, or notes on the selected channel (808 lines), overdub on every loop.
- Waveform of each sample with START (click to set), ATTACK and DECAY shown.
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
| v0.9.0 | Fine pitch in cents (Shift / Ctrl + drag on pitch bars, step PITCH boxes and the PITCH knob, or type e.g. 0.35), metronome (MET), KEYS: NOTES mode (play and record 808 lines from a MIDI keyboard), waveform with START / DECAY in the SOUND tab, larger user guide that scrolls, text that stays readable in small windows, MIDI OUT VELOCITY up to 200% and in MIDI export |
| v0.8.1 | In Palmos Standalone: tempo and meter are always Palmos' own (no PROJECT / OWN switches). No change in REAPER |
| v0.8.0 | Undo / redo, factory patterns and pattern library, 20 built-in sounds, Palmos_Helper (replaces Palmos_MIDI_Export). Fix: the built-in 808s play C |
| v0.7.0 | Song mode, FILL, grooves, key / scale lock, round robin, per-step decay / start |
| v0.6.0 | EQ, drive, compressor, humanize, reverb, delay, RANDOM BEAT |
| v0.5.0 | User guide, TIPS, MIDI export |

## Licence

Palmos is free software: you can redistribute it and / or modify it under the terms of the GNU General Public License as published by the Free Software Foundation, version 3 or (at your option) any later version. It comes with no warranty. See [LICENSE](LICENSE).

Palmos Standalone uses third-party libraries under compatible licences: see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Code signing policy

Free code signing provided by [SignPath.io](https://about.signpath.io), certificate by [SignPath Foundation](https://signpath.org) *(planned: releases are not code-signed yet)*.

- **Signed:** only `Palmos.exe` (released as `Palmos_Standalone_v….exe`), built by GitHub Actions from this repository ([release workflow](.github/workflows/release.yml)).
- **Team:** committer, reviewer and approver: [Dimitris (apoplous)](https://github.com/apoplous). Every signing request is approved by hand; multi-factor authentication is used on GitHub and SignPath.
- **Privacy:** Palmos and Palmos Standalone make no network connections and send no data anywhere. Settings, projects and the pattern library are files on your computer.

Details: [CODE_SIGNING_POLICY.md](CODE_SIGNING_POLICY.md).

© 2026 apoplous.tech
