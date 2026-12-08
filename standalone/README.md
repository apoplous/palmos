# Palmos Standalone (Windows)

A portable Windows program (one `.exe`, no installer) that runs Palmos without REAPER.

`Palmos.jsfx` is **not changed** for this. The program is a small host built on the [ysfx](https://github.com/JoepVanlier/ysfx) library (Apache-2.0), which compiles and runs JSFX outside REAPER. Palmos asks its host for tempo, play / stop and position, exactly as it does in REAPER; here the program answers.

![Palmos running inside ysfx](docs/palmos-in-ysfx.png)

## Plan

| Step | What | Status |
|---|---|---|
| 1 | Compatibility test: Palmos inside the real ysfx engine, headless (Linux) | **done** |
| 2 | The program: transport bar (play / stop, BPM, meter), WASAPI audio, MIDI input, menus, drag and drop, open / save project | **first version** |
| 3 | Windows build on GitHub Actions: a portable `.exe` as a download, tests on a real Windows machine | **first version** |
| 4 | Host-side features: export audio (WAV: pattern × N or the song, tail, stems, 44.1 / 48 / 96 kHz, 16 / 24-bit), export MIDI file, pattern library on disk | **first version** |

Settings and the pattern library are kept next to the `.exe` (portable).

## The program (v0.1.2)

- **Top bar:** FILE menu (new, open, save, export audio), PLAY / STOP (also the space bar), position, level meter, audio device and buffer size, MIDI input.
- **Tempo and meter** are set in Palmos (TEMPO / METER). In the standalone Palmos has no PROJECT / OWN switches: the host sets `gmem[7] = 1` and Palmos keeps its own tempo and meter (projects from 0.1.0 take over their saved tempo once).
- **Below:** Palmos itself, filling the window (UI SIZE: Auto scales it).
- **Projects:** `.palmos` files (Palmos state + tempo + meter). The last project opens at start; a `.palmos` file can be dropped on the window or given on the command line.
- **Export audio:** pattern × N or the song, tail in seconds, stems (one file per Palmos output), 44.1 / 48 / 96 kHz, 16 / 24-bit. Renders offline (about 17× real time), in the background. Palmos' metronome (MET) is never in the exported file.
- **Export MIDI:** the EXPORT button inside Palmos now writes a `.mid` file (one track, or one track per channel).
- **Pattern library:** `PalmosLibrary.txt` next to the exe (same format as Palmos_Helper's library file, so it can be copied between REAPER and the standalone).
- **Portable:** `Palmos.ini` and the library are kept next to `Palmos.exe`; if that folder is read-only, in `%APPDATA%\Palmos`.
- **Not yet:** MIDI out channels have no MIDI output in the standalone; typing Greek letters into Palmos text boxes (ysfx takes Latin-1 keys only).

## Building

- `build_windows.sh` cross-compiles `build/Palmos.exe` on Linux with MinGW-w64 (third-party sources are fetched at pinned commits). `build_windows.sh tests` also builds the tests as Windows programs.
- `.github/workflows/standalone.yml` does the same on GitHub, runs the tests and a GUI smoke test on a Windows machine, keeps `Palmos.exe` as a download (Actions > standalone > Palmos-Windows) and publishes the test results to the `ci-results` branch.
- `tests/engine_test.cpp` tests the engine (transport, projects, MIDI export, library file, audio export); `tests/host_test.cpp` tests Palmos inside ysfx.

## Step 1 results

`tests/build_and_run.sh` builds ysfx at a pinned commit and runs `tests/host_test.cpp`; `tests/compare_reference.py` compares the audio with the reference interpreter in `../test`. Everything passes:

- Palmos v0.8.0 loads and compiles; 16 outputs; `@gfx` size 1100 × 790.
- With the host's transport at 140 BPM it plays the demo pattern; the attack times and the loudness match the reference interpreter.
- Offline rendering runs at about 17× real time (one minute of audio in 3.5 s) on one core: audio export will be fast.
- The whole UI draws, with real fonts. Mouse clicks edit steps.
- Menus (`gfx_showmenu`) reach the host, and its answer is applied.
- A dropped WAV file loads into a channel.
- State saves and loads into a fresh instance (this is the project file of the standalone).
- gmem works both ways, so the host can take the place of Palmos_Helper (MIDI export, pattern library on disk).

### Patch to ysfx

ysfx does not save strings in a plugin's state (`file_string` in `@serialize` is a TODO there), so channel names and sample paths were lost in projects. `patches/ysfx-serializer-strings.patch` implements it (length + bytes); the build scripts apply it.

### Things the host must handle

- **Ctrl + letter keys:** ysfx turns Ctrl+Z into code 282, while Palmos (like REAPER) expects 26. The host sends the control codes itself (Ctrl+C = 3, Ctrl+V = 22, Ctrl+Y = 25, Ctrl+Z = 26).
- **Menus:** the host draws the menu Palmos asks for, including submenus (`>` / `<`), checked items (`!`), greyed items (`#`) and separators. ysfx has a parser for this (`ysfx_parse_menu`).
- **gmem from the host:** there is no public ysfx call for it yet. The test uses the library's internal `get_gmem_address` plus the EEL2 allocator; the program will do the same, or add a small public function to ysfx.

## Licences

Palmos and Palmos Standalone are GPL-3.0-or-later. The ysfx library is Apache-2.0 (its JUCE plugin, which is not used here, is AGPL); WDL is zlib-style; miniaudio and dr_libs are public domain / MIT-0. See `THIRD_PARTY_NOTICES.md` in the repository root. Releases are built by `.github/workflows/release.yml` (run by hand), which signs `Palmos.exe` through SignPath once the project is approved.
