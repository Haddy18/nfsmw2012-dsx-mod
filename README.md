# NFS Most Wanted (2012) DSX mod

![Need for Speed: Most Wanted (2012)](docs/cover-keyart.jpg)

Adaptive triggers, haptics, rumble and lightbar for **Need for Speed: Most Wanted (2012)**
on PC, through [DSX](https://store.steampowered.com/app/1812620/DSX/).

The plugin reads the car data, derives the trigger effects and rumble, and
sends them to DSX's Mod System. The game can use the Xbox (or PS4) profile in
DSX, and DSX applies the triggers and the rumble to the DualSense. No
TrueControllerFix and no direct HID access are needed.

The car data map was mapped from scratch on `NFS13.exe` v1.5.0.0 (see
[docs/nfs-mw-2012-detection.md](docs/nfs-mw-2012-detection.md)). The plugin
reads the field offsets from `NFSMW2012DualSenseTriggers.ini`, so the map can be
updated without a rebuild.

## What it does

| Input | Effect |
|---|---|
| R2, accelerating | resistance grows with the throttle, and gets firmer on wheelspin |
| R2, rev limiter | a light buzz near the redline |
| L2, braking | resistance grows with the deceleration, and gets firmer when the front wheels lock |
| Gear change | a short blip on both triggers |
| Impacts, wheelspin, wheel lock, gear change, engine | haptics (rumble on a pad without haptics) |
| Lightbar | blue cruising or standing still, green to yellow to red while accelerating with RPM, red braking, red/white blink at the rev limiter |
| Lightbar, police pursuit | flashes red/blue while the police chase you, and is solid blue during the cooldown zone after losing the police |

Everything switches off in menus, on pause, while loading and when standing
still, and the triggers return to your DSX profile. The lightbar also goes back
to your DSX profile in menus, on pause and while loading.

> **Store support:** the **EA app** and **Steam** versions of the game are
> supported. Both ship the same `NFS13.exe` (v1.5.0.0, same SHA-256), so the
> pointer chains and offsets work on both.

## Requirements

- Need for Speed: Most Wanted (2012) on PC (**EA app** or **Steam**,
  `NFS13.exe` v1.5.0.0, 32-bit).
- An ASI loader in the game folder: `dinput8.dll` next to `NFS13.exe`
  (for example [Ultimate ASI Loader](https://github.com/ThirteenAG/Ultimate-ASI-Loader),
  32-bit build).
  With Ultimate ASI Loader, `scripts\global.ini` must contain
  `DontLoadFromDllMain=0`: in its default mode the loader crashes this game at
  startup, even with no plugin. That `global.ini` is in the release zip (and
  in this repository).
- A DualSense for haptics. A DualShock 4 has no haptics, so the mod sends
  rumble instead.
- DSX 3.2 or newer, running.
- In DSX: **Settings → Networking → Mod System** on (or **Incoming UDP** on,
  which the helper uses as a fallback).
- In DSX: the **Xbox** or **PS4** profile for the game. Do not use a PS5
  profile: the game does not see that virtual controller.
- Steam Input disabled for the game (Properties → Controller → Disable Steam
  Input).

## Install

1. Download `nfsmw2012-dsx-0.3.0.zip` from the releases page.
2. Copy its contents into `...\Need for Speed(TM) Most Wanted\scripts\`
   (create `scripts` if it does not exist, or merge it if it does):
   - `NFSMW2012DualSenseTriggers.asi`
   - `NFSMW2012DSXHelper.exe`
   - `NFSMW2012DualSenseTriggers.ini`
   - `global.ini` (loader setting above; merge it if you already have one)
3. Put `dinput8.dll` (Ultimate ASI Loader) in the game folder, next to
   `NFS13.exe`, if you do not have one there already.
4. Start the game. There is no key to press and no menu to open.

To remove the mod, delete the three `NFSMW2012*` files from `scripts`.

## Verify

- `%LOCALAPPDATA%\nfsmw2012-dsxhelper.log`: says pipe or UDP, DSX replies and
  diagnostics.
- DSX Settings → Networking live feed shows packets from `nfsmw2012-dsx`.

There is no log file by default. With `LogTelemetry=1` in the ini,
`scripts\NFSMW2012DualSenseTriggers.log` says that the DSX queue is ready and
that the helper started, whether car data was found, each lightbar change,
the reset to the DSX profile, the pursuit changes, and the car data and the
chosen effects twice a second.

## Settings

`NFSMW2012DualSenseTriggers.ini`, next to the `.asi`, holds every number. The
mod reads it when the game starts, so close the game, edit the file, and start
again. Delete the file, or a line, to use the built-in defaults. `0` is off,
`1` is on. Every key is commented in the file: throttle, brake, wheelspin,
wheel lock, rev limiter, shift blip, collisions, smoothing, rumble, lightbar
colours and the log (`LogTelemetry=1` writes `NFSMW2012DualSenseTriggers.log`).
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
[docs/nfs-mw-2012-detection.md](docs/nfs-mw-2012-detection.md).

## Build

```bash
./build.sh              # -> build/NFSMW2012DualSenseTriggers.asi and build/NFSMW2012DSXHelper.exe
./package.sh 0.3.0      # -> dist/nfsmw2012-dsx-0.3.0.zip
```

Needs 32-bit MinGW-w64 (`i686-w64-mingw32-g++` and `i686-w64-mingw32-gcc`), for
example in MSYS2: `pacman -S mingw-w64-i686-gcc`.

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

The [Verify](#verify) section lists the lines a healthy session shows.

### Build and test

```bash
./build.sh              # -> build/...asi and build/...exe
./package.sh 0.3.0      # -> dist/...zip (release and source)
```

Needs 32-bit MinGW-w64 (`i686-w64-mingw32-g++` and `i686-w64-mingw32-gcc`),
for example in MSYS2: `pacman -S mingw-w64-i686-gcc`.

There is no automated test suite: the only end-to-end check is a game session
with DSX, the logs, and the DSX **Settings → Networking** live feed.

### Pull requests

- One change per pull request. Say what it changes and why.
- The car data map is `[Telemetry]` in `NFSMW2012DualSenseTriggers.ini`. To find
  or check a map, use `tools/probe.py` and `tools/mwmem.py`, and follow
  [docs/nfs-mw-2012-detection.md](docs/nfs-mw-2012-detection.md). A map update
  needs no code change.
- Play the change in game with DSX and send the logs from that session.
- New tunables go in the `.ini` comments, the built-in defaults in the code and
  the Settings section of this README.
- Keep the code, comments and docs in English.
- Contributions are MIT-licensed, like this project.

## Credits

- NFS Most Wanted (2012) memory research used as hints:
  [NIVSAYZ-2/Hawaii-Revival-Mod](https://github.com/NIVSAYZ-2/Hawaii-Revival-Mod)
  (`hr_camera.cpp`, player entity chain),
  [Krashgamer/NFSMW2012FpsUnlock](https://github.com/Krashgamer/NFSMW2012FpsUnlock)
  (Ultimate ASI Loader `global.ini` setting for this game).
- Trigger effect documentation: Nielk1.
- Effect design informed by Gran Turismo 7, the F1 games,
  [ForzaDualSense](https://github.com/patmagauran/ForzaDualSense) and
  [HorizonHaptics](https://github.com/haritha99ch/HorizonHaptics).
- DSX Mod System helper pattern: the Watch Dogs DSX mod by Haddy18.
- Game key art: Electronic Arts / Criterion Games. Used only to identify the
  game.

## License

MIT, see [LICENSE](LICENSE).
