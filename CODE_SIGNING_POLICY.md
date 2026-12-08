# Code signing policy

Free code signing provided by [SignPath.io](https://about.signpath.io), certificate by [SignPath Foundation](https://signpath.org).
*(Applied for; until it is approved, releases are not signed.)*

## What is signed

Only `Palmos.exe` (Palmos Standalone for Windows, released as `Palmos_Standalone_v….exe`), built by GitHub Actions from this public repository (`.github/workflows/release.yml`). Nothing else is signed with the project's certificate; the third-party libraries listed in `THIRD_PARTY_NOTICES.md` are compiled from their published source code into the exe.

## Team roles

| Role | Who |
|---|---|
| Committers and reviewers | [Dimitris (apoplous)](https://github.com/apoplous) |
| Approvers | [Dimitris (apoplous)](https://github.com/apoplous) |

Every signing request is approved by hand. All team members use multi-factor authentication on GitHub and SignPath.

## Privacy

Palmos and Palmos Standalone do not send any data anywhere: they make no network connections. Projects, settings (`Palmos.ini`) and the pattern library (`PalmosLibrary.txt`) are files on your own computer, next to `Palmos.exe` (or in `%APPDATA%\Palmos` when that folder is read-only). The program changes nothing else on the system and needs no installation; to remove it, delete those files.
