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

## Tools

- `tools/mwmem.py`: read-only process reader and the `player_vehicle()` /
  `player_entity()` chains.
- `tools/probe.py`:
  - `info`: resolves `vb` and prints the current fields.
  - `fields`: prints the offset map.
  - `live [--hz N]`: prints speed, rpm, gear, throttle and slips live.

## Known limits

- The globals and the structural offsets are for `NFS13.exe` v1.5.0.0
  (32-bit, base `0x400000`). A different exe version would need the chain
  updated in `main.cpp`; the field offsets are in the `.ini`.
- The front axle has one shared wheel record, so left and right front wheels
  are not distinguished (the game exposes one front wheel value and two rear
  values).
- Rapid checks: the effect logic and strengths are the same as the NFS 2015
  and NFS Heat DSX mods; only the telemetry source differs.
