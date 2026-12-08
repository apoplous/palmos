# Third-party software

Palmos (`Palmos.jsfx`, `Palmos_Helper.lua`) contains no third-party code.

Palmos Standalone (`Palmos.exe`) is built with these libraries. Their licences are compatible with the GNU GPL v3; the full texts are in `THIRD_PARTY_LICENSES.txt` next to each release.

| Library | Use | Licence |
|---|---|---|
| [ysfx](https://github.com/JoepVanlier/ysfx) (Jean Pierre Cimalando, Joep Vanlier and contributors) | runs Palmos.jsfx outside REAPER | Apache-2.0 |
| [WDL / EEL2 / LICE](https://www.cockos.com/wdl/) (Cockos Incorporated and contributors), part of ysfx | JSFX compiler, graphics | zlib-style licence |
| [dr_libs](https://github.com/mackron/dr_libs) (David Reid), part of ysfx | reading WAV / FLAC / MP3 samples | public domain (Unlicense) or MIT-0 |
| [stb_image](https://github.com/nothings/stb) (Sean Barrett), part of ysfx | images | MIT or public domain |
| [JSON for Modern C++](https://github.com/nlohmann/json) (Niels Lohmann), part of ysfx | | MIT |
| [miniaudio](https://github.com/mackron/miniaudio) (David Reid) | audio output (WASAPI) | public domain (Unlicense) or MIT-0 |

## Changes to ysfx

As the Apache-2.0 licence asks, changes are stated: `standalone/patches/ysfx-serializer-strings.patch` implements `file_string` in ysfx's state serializer (strings are saved as a 32-bit length followed by the bytes), so channel names and sample paths are kept in projects.
