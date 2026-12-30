# NFS Most Wanted (2012) DSX mod — reference

Settings, how it works, build and contributing. For install and troubleshooting
see the [README](../README.md).

## Settings

`NFSMW2012DualSenseTriggers.ini`, next to the `.asi`, holds every number. The
mod reads it when the game starts, so close the game, edit the file, and start
again. Delete the file, or a line, to use the built-in defaults. `0` is off,
`1` is on. Every key is commented in the file: throttle, brake, wheelspin,
wheel lock, rev limiter, shift blip, collisions, smoothing, rumble, lightbar
colours and the log (`LogTelemetry=1` writes `NFSMW2012DualSenseTriggers.log`;
`LogTelemetry=0` writes no log file).
`[Lightbar]` holds the lightbar on/off switch, brightness, the colours
(`IdleColor`, `AccelLowColor`, `AccelMidColor`, `AccelHighColor`, `BrakeColor`,
`LimiterColor`, `LimiterBlinkColor`, `PursuitColorA`, `PursuitColorB`,
`SafeColor`) as `R,G,B`, the limiter blink (`LimiterBlink`, `LimiterBlinkHz`),
the pursuit flash (`PursuitEnabled`, `PursuitBlinkHz`) and the safe-zone colour
(`SafeEnabled`).

The strengths are: trigger resistance is 1-8
(`MinResistance`/`MaxResistance` 1..4 on R2, 1..7 on L2, wheelspin +3, wheel
lock towards 8, shift blip 4, rev-limiter buzz 2 at 30 Hz) and the haptics use
the same mix and intensities. `[Telemetry]` holds the NFS Most Wanted (2012)
car data map:

```ini
[Telemetry]
Rpm=0x1F00
Speed=0xB18
Throttle=0x1AA0
Gear=0x1F3C
WheelBase=0x9FC
WheelSpeed=0x118
WheelStride=0x1D0
EngineObject=0x4B0
EngineIndex=0x4B4
EngineTable=0x28
Idle=0x2C
Redline=0x38
GameModeGlobal=0x10EDAD0
VehicleMgrGlobal=0x10EDB04
```

The offsets are from the player's vehicle physics object. `WheelSpeed` is the
wheel rim speed (m/s): the plugin derives the slip as
`(wheel[i] - speed) / max(|speed|, 1.0)`. Wheel 0 is a front wheel, 1 and 2 are
the rear wheels; the front lock effect looks at the front slip and the
wheelspin effect at all of them. `Idle` and `Redline` are read from the car's
engine table (`EngineObject`/`EngineIndex`/`EngineTable`), so they follow the
current car.

## Tools: checking the map

`tools/` has read-only Python 3 scripts (need `numpy`):

- `mwmem.py`: memory reader and the vehicle chain resolver.
- `probe.py`: `info`, `fields`, `live` (prints car data live while driving).
- `winput.py`: screenshot, focus and key helpers used during the research.

Quick start, with the game running and the car in free roam:

```bash
python tools/probe.py info
python tools/probe.py live
```

Full details of the chain, the fields and how they were found are in
[docs/nfs-mw-2012-detection.md](nfs-mw-2012-detection.md).

## How it works

- A background thread resolves the player's vehicle physics object through the
  fixed globals of `NFS13.exe` v1.5.0.0 (32-bit pointers, no ASLR), reads the car
  data, and derives the trigger effects and rumble.
- Packets go through shared memory (`Local\NFSMW2012DsxQueue`) to
  `NFSMW2012DSXHelper.exe`, a separate process, because DSX ignores trigger
  packets sent from inside the game process. The plugin starts the helper when
  the game starts.
- While accelerating, the lightbar colour is interpolated from green at low
  RPM to yellow in the middle and red at the redline, and it blinks between
  red and white at the rev limiter. During a police pursuit it flashes between
  `PursuitColorA` and `PursuitColorB`; during the cooldown after losing the
  police (chase state 3) it is solid `SafeColor`, and it returns to the driving
  colours when the cooldown ends. The colour changes are sent at most 30 times
  a second to keep the gradient smooth.
- The helper sends `TriggerUpdate`, `Haptics` and `RGBUpdate` packets to DSX
  through the mod pipe (`\\.\pipe\DSX.Mod.v1`) and falls back to UDP with the
  port from `DSX_UDP_PortNumber.txt` (6969 by default). On a pad without haptics
  (a DualShock 4) it sends `Rumble` (type 9) instead. It sends a keep-alive
  every second, and sends `ResetToUserSettings` when the game closes or while
  paused, so the triggers and the lightbar go back to your DSX profile.

## Verify lines

- `%LOCALAPPDATA%\nfsmw2012-dsxhelper.log`: says pipe or UDP, DSX replies and
  diagnostics.
- `scripts\NFSMW2012DualSenseTriggers.log` (with `LogTelemetry=1`): says the
  DSX queue is ready, the helper started, whether car data was found, each
  lightbar change, the reset to the DSX profile, the pursuit changes, and the
  car data and the chosen effects twice a second.

## Build

```bash
./build.sh              # -> build/NFSMW2012DualSenseTriggers.asi and build/NFSMW2012DSXHelper.exe
./package.sh 0.3.0      # -> dist/nfsmw2012-dsx-0.3.0.zip
```

Needs 32-bit MinGW-w64 (`i686-w64-mingw32-g++` and `i686-w64-mingw32-gcc`), for
example in MSYS2: `pacman -S mingw-w64-i686-gcc`.

There is no automated test suite: the only end-to-end check is a game session
with DSX, the logs, and the DSX **Settings → Networking** live feed.

## Contributing

Bug reports, fixes, new effects and updates for other game builds are welcome.
Open an issue before a larger change, so the approach stays in one line.

### Report a bug or a mod that does not work

Open an issue with the **Bug report** template. Send logs as text or files, not
screenshots, and send both from the **same game session**:

- `scripts\NFSMW2012DualSenseTriggers.log` (in the game folder, next to the `.asi`)
- `%LOCALAPPDATA%\nfsmw2012-dsxhelper.log`

Before you start:

1. Close the game and delete both log files.
2. In `NFSMW2012DualSenseTriggers.ini` set `LogTelemetry=1`.
3. Start DSX (**Settings → Networking → Mod System** on, **Xbox** or **PS4**
   profile for the game, not PS5), then the game.
4. Drive 2-3 minutes: accelerate, shift, brake to a stop, hit something.
5. Close the game and send both logs with the issue. Say the game version and
   store, mod version, DSX version, controller model and whether Steam Input is
   off.

### Pull requests

- One change per pull request. Say what it changes and why.
- The car data map is `[Telemetry]` in `NFSMW2012DualSenseTriggers.ini`. To find
  or check a map, use `tools/probe.py` and `tools/mwmem.py`, and follow
  [docs/nfs-mw-2012-detection.md](nfs-mw-2012-detection.md). A map update needs
  no code change.
- Play the change in game with DSX and send the logs from that session.
- New tunables go in the `.ini` comments, the built-in defaults in the code and
  the Settings section above.
- Keep the code, comments and docs in English.
- Contributions are MIT-licensed, like this project.
