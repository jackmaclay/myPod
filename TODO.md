# TODO

## Needs Jack
- Set the Soulseek login in Settings (neither Soulseek nor Spotify is set on this Mac since the logic board wipe). Real downloads are untested until then.
- Run Send to iPod from the app's own screen once, end to end (the pieces were tested separately).

## Open
- The public `arm64` DMG on v3.10.0 was built before the "why songs were not found" warning. Rebuild and replace it, or release 3.10.1 for both.
- Intel build (launched under Rosetta only) is untested on a real Intel Mac: the friend's run is the first.
- Promo videos with the `app-promo-video` skill (long cut, and an AI cut where Claude Code drives the `sldl-dl` CLI). Made-up playlists and a scratch music/iPod folder only: never the real `~/Music`, `~/.config/sldl` or a connected iPod. Downloads and iPod sends are faked behind the scenes, not run.
- Invoice app release build (`~/Coding/Apps/Computer/invoice-release`, 1.2.0): needs `APPLE_ID`, `APPLE_TEAM_ID`, `APPLE_APP_SPECIFIC_PASSWORD` from `invoice-generator/.env`.
- Songs Soulseek did not have (8): Total Eclipse of the Heart, Because of You, Since U Be Gone, Comfortable (Aeris Roves), Never Felt So Free, 2 seater (dj gummy bear), Vision (Mo'Kalamity), When I'm with You. Retry later.
- Classic's "daft crush" is Daft Punk - Instant Crush (Heartik's Filterwork Remix) (same 6:56 length as the Mac copy in `set` and `wind up`). Retitle it on the iPod, with Jack's go-ahead.

- `~/Music/Playlists/set/unidentified.wav` (5:47, also the classic's "unidentified") is Glue & Apricots (Kerry's Version) - Bicep (Jack, 2026-11-25). Rename the file and retitle it on the iPod, with Jack's go-ahead.

## Parked
- Rust or a Windows version. Stay on Electron; reconsider only if Windows is built. A friend with an iPod asked (2026-12-07); decision: she uses a Mac instead. The iPod parts (afconvert, device detection, eject, USB reset, Music sync) are macOS-only, so a Windows port is 1 to 2 weeks plus a Windows test machine and a code-signing certificate.

## Done
- Intel (x64) DMG added to the v3.10.0 release (2026-12-26).
- Published v3.10.0 as a public GitHub release (2026-12-08), DMG attached. Not hosted on jdmm.dev: the app downloads via Soulseek, so it stays off the freelance brand (Jack).
- 3.10.0: Python (pygpod, pyusb, libusb) bundled in the app, no install or internet needed.
- Warning on the Download page explaining why songs were not found.
