# NFS Most Wanted (2012): how the car data map was found

`NFS13.exe` (Need for Speed: Most Wanted 2012) is a 32-bit image that loads at
`0x400000` with no ASLR. It runs on Criterion's engine, not Frostbite, so the
NFS 2015 and NFS Heat offsets and pointer chains do not apply.

The exe on disk is encrypted by the DRM. All analysis was done on the running
process (`ReadProcessMemory` with `tools/mwmem.py`). A dump of the decrypted
image from memory (base `0x400000`) was used for static reading of the getter
functions.

## Final map (in `NFSMW2012DualSenseTriggers.ini`)

The base `vb` is the **player's vehicle physics object**. It is reached through
fixed absolute globals of the 1.5.0.0 exe (they already include `0x400000`):

```
game mode  [0x10EDAD0] -> +8 -> +0x2F3DC -> +0xA6B4 (slot)
           -> +0x10 + slot*0x7F0 + 0xA0          = player index
vehicle    [0x10EDB04] -> +4                      = vehicle manager
           -> +0x55C48 + index*4                  = vehicle id
           -> +0x53220                            = vehicle array
           -> array + id*8 + 4                    = vb
```

Fields inside `vb` (f32 unless noted):

| Field | Offset | Meaning |
|---|---|---|
| `Rpm` | `0x1F00` | engine RPM (also stored as 4 copies) |
| `Speed` | `0xB18` | signed forward speed, m/s (same as wheel 0 `+0x11C`) |
| `Throttle` | `0x1AA0` | accelerator, 0..1 |
| `Gear` | `0x1F3C` | int32: `0` = reverse/neutral, `1` = 1st, `2` = 2nd, ... |
| `WheelBase` | `0x9FC` | wheel 0 record; stride `0x1D0` (wheel 0 front, 1 and 2 rear, 3 unused) |
| `WheelSpeed` | `+0x118` from wheel record | wheel rim speed, m/s, signed |
| `EngineObject` | `0x4B0` | pointer to the engine data object |
| `EngineIndex` | `0x4B4` | offset inside the engine table (u32) |
| `EngineTable` | `0x28` from `EngineObject` | pointer to the engine constants table |
| `Idle` | `0x2C` from `EngineTable + EngineIndex` | idle RPM (1000 in the tested car) |
| `Redline` | `0x38` from `EngineTable + EngineIndex` | max RPM (6800 in the tested car, matches `GetPlayerMaxRPM`) |

The plugin shifts the raw gear by one (`raw + 1` when `raw >= 1`, else `0`) so
the effect logic keeps the NFS 2015 convention (`0` = reverse/neutral,
`2` = 1st) without changes.

### Slip

The game has no slip-ratio field in `vb`. Each wheel record stores the rim
speed at `+0x118` (m/s) and the wheel contact speed at `+0x11C` (equal to the
car speed). The plugin derives:

```
slip[i] = (wheelSpeed[i] - speed) / max(|speed|, 1.0)
```

This gives `-1` when the wheel is locked (rim speed 0 while moving), `0` when
rolling, and positive values on wheelspin (rear wheels reached +1.5..+6 on
launch). Wheel 0 is a front wheel; wheels 1 and 2 are the rear pair. The
plugin mirrors the front slip into `slip[0..1]` and puts the rear slips in
`slip[2..3]`, so the shared effect logic checks front lock only on the front
wheel and wheelspin on all wheels.

## How it was found

1. **Player entity chain**: from the public research of
   [Hawaii-Revival-Mod](https://github.com/NIVSAYZ-2/Hawaii-Revival-Mod)
   (`hr_camera.cpp`): `game mode` global and the player slot/index lookup.
   That gives the player's index without scanning.
2. **Getters in the decrypted image**: the game's own property getters and
   their strings (`GetPlayerGas`, `GetPlayerVehicleGear`, `GetPlayerRPM`,
   `GetPlayerMaxRPM`, `GetPlayerSpeed`, ...) were located in the memory dump
   and read:
   - `GetPlayerGas` reads `[vb+0x1AA0]`.
   - `GetPlayerVehicleGear` reads `[vb+0x1F3C]`.
   - `GetPlayerRPM` reads `[vb+0x1F00] * [vb+0x1EF0]` (factor 1.0).
   - `GetPlayerMaxRPM` follows `vb+0x4B0`/`vb+0x4B4`, then reads `+0x38` from
     `table + index`. The same table has the idle RPM at `+0x2C`.
3. **Vehicle physics object**: the vehicle manager global is the one the
   game's player getters use (`[0x10EDB04] -> +4`), the id/array offsets were
   read from the same getters, and the candidate was cross-checked live
   (acceleration, braking, handbrake, reverse, gear changes).
4. **Speed and wheels**: `vb+0xB18` equals the HUD speed (`speed * 3.6`) and
   matches the speed read from the player entity (`ent+0x1BFC`). The wheel
   records at `vb+0x9FC` with stride `0x1D0` showed:
   - wheel 0 locks to 0 under braking, wheels 1 and 2 lock under handbrake;
   - wheels 1 and 2 spin faster than the car on launch (wheelspin), wheel 0
     does not;
   - wheel 3 holds NaN and is unused.
   `+0x118` proved to be the rim speed in m/s (constant ratio to the car speed
   while rolling), which avoids needing a per-car wheel radius.

## How the plugin reads it

- 32-bit pointers (`uint32_t`), `ReadProcessMemory(GetCurrentProcess())`.
- If the game is in a menu or loading, one of the pointers is `0xFFFFFFFF` or
  invalid; the plugin retries every 500 ms and releases the triggers until the
  car data is sane again. Sanity checks: idle 300..3000, redline
  2000..20000, rpm in (0, redline * 1.3), |speed| < 150 m/s, throttle
  -0.1..1.1, mapped gear <= 10.
- The car's idle and redline come from the engine table, so they follow the
  current car when you change vehicles.

## Police / pursuit state

The same decrypted `NFS13_mem.bin` image was analysed with REA 7.1.0
(`inspect-with-objdump`) and the game's keyscope registration functions
(`0xa4e2f0` for fields, `0xa4e350` for getters). The registration table for
the `Player` keyscope is at `0x6D2600` and names the police getters:
`AreActiveCops`, `CopsInChase`, `CopsImmobilisedInChase`, `HasChaseStarted`,
`IsInChase`, `TimeSinceCopsLastSawPlayer`, `Heat`, `ChaseHeat`, `HeatProgress`,
`ChanceOfEscape`, `TimeInChase`, etc. The `DrivingFactsManager` keyscope is
registered at `0x63F8A0` and gives `ClosestCopRaceCarIndex`,
`BearingToClosestCopBehind`, `DistanceToClosestCopBehind`,
`DistanceToClosestChasingCop` and `DistanceToClosestNonChasingCop`.

The local player's state is reached from the same `world` pointer the plugin
already uses (`[GAME_MODE_GLOBAL] + 8`; the game also keeps it at
`[0x1177868]`):

```
v1           = [world + 0x2F3DC]
player_index = [v1 + 0xA6B4]                  = slot (stride 0x7F0 in v1)
state_array  = [world + 0x2F410]
state        = state_array + player_index * 0x8B0
facts        = world + 0x24F70                 = DrivingFactsManager
```

Fields read by the getters (from the disassembly of the callbacks):

| Value | Address | Getter / evidence |
|---|---|---|
| Chase state (`0` none, `1` chase, `3` cooldown) | `state + 0x89C` (i32) | `HasChaseStarted` `0x6DB740`, `IsInChase` `0x6DB640`, `HeatLevelInt` `0x66A7B0` |
| Cops in chase | `state + 0x88C` (i32) | `CopsInChase` `0x6DB770` |
| Cops immobilised in chase | `state + 0x890` (i32) | `CopsImmobilisedInChase` `0x6DB7A0` |
| Chance of escape | `state + 0x870` (f32) | `ChanceOfEscape` `0x6DB890` |
| Heat (local player) | `v1 + player_index * 0x7F0 + 0x3E8` (f32) | `HeatLevelInt` `0x66A7B0` |
| Closest cop race-car index (`-1` none) | `facts + 0x694` (i32) | getter `0x653020` |
| Closest cop behind, race-car index | `facts + 0x698` (i32) | `0x63F9A0` |
| Bearing to closest cop behind | `facts + 0x6A0` (f32) | `BearingToClosestCopBehind` field |
| Distance to closest cop behind | `facts + 0x6A4` (f32) | `DistanceToClosestCopBehind` field |
| Distance to closest chasing cop | `facts + 0x6A8` (f32) | `DistanceToClosestChasingCop` field |
| Distance to closest non-chasing cop | `facts + 0x6AC` (f32) | `DistanceToClosestNonChasingCop` field |
| Race-car array pointer | `facts + 0x6C0` (ptr) | `[rc + idx*4 + 0xA5D0]` gives the vehicle object |

`Player` keyscope fields on the calling context (useful if the context is
resolved live): `Heat`/`ChaseHeat` at `+0x3D8` (f32), `WasBusted` at `+0x434`
(bool), `CopsCloseEnoughToBust` at `+0x439` (bool), `IsInChaseOrBust` at
`+0x433` (bool), `TimeSinceLastCopTakedown` at `+0x7B0` (f32),
`TimeSinceCopsLastSawPlayer` at `+0x7B8` (f32). The context also holds
`+0x94 = world`, `+0x98 = player_index`, `+0xA0 = vehicle id`.

`tools/probe.py police` prints the pursuit state live with these offsets
(`tools/mwmem.py: player_pursuit()`). The plugin reads `chase_state` (`+0x89C`)
and uses `PursuitColorA`/`PursuitColorB` to flash the lightbar while it is `1`.
State `3` (cooldown) shows the solid `SafeColor` blue; state `4` (post-chase
notice) returns to the normal driving colours.
The log line `pursuit: valid=... chase=... cops=... heat=...` records each
change. The offsets come from static analysis of the decrypted image; check
`chase=1` in the log during a pursuit on the first live run.

## Tools

- `tools/mwmem.py`: read-only process reader and the `player_vehicle()` /
  `player_entity()` / `player_pursuit()` chains.
- `tools/probe.py`:
  - `info`: resolves `vb` and prints the current fields.
  - `fields`: prints the offset map.
  - `live [--hz N]`: prints speed, rpm, gear, throttle and slips live;
  - `police [--hz N] [--secs S]`: prints chase state, cops in chase, heat,
    chance of escape and distance/bearing to the closest cop.

## Known limits

- The globals and the structural offsets are for `NFS13.exe` v1.5.0.0
  (32-bit, base `0x400000`). A different exe version would need the chain
  updated in `main.cpp`; the field offsets are in the `.ini`.
- The front axle has one shared wheel record, so left and right front wheels
  are not distinguished (the game exposes one front wheel value and two rear
  values).
- Rapid checks: the effect logic and strengths are the same as the NFS 2015
  and NFS Heat DSX mods; only the telemetry source differs.
