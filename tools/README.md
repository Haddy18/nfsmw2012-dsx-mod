# NFS Most Wanted (2012) telemetry tools

Read-only Python 3 scripts (need `numpy`) that attach to the running
`NFS13.exe` with `OpenProcess` + `ReadProcessMemory`. Nothing is written to the
game.

## Files

- `mwmem.py`: process reader (`Mem`) and the player chains
  (`player_vehicle()` for the physics object used by the mod, `player_entity()`
  for the player's car entity, `player_pursuit()` for the police/pursuit state).
- `probe.py`: guided checks:
  - `info`: `vb`, player index and the current car data;
  - `fields`: the offset map;
  - `live`: prints speed, rpm, gear, throttle and slips live;
  - `police [--hz N] [--secs S]`: prints chase state, cops in chase, heat,
    chance of escape and distance/bearing to the closest cop.
- `winput.py`: screenshot, focus and key helpers used during the research
  (Windows).

Quick start, with the game running and the car in free roam:

```bash
python tools/probe.py info
python tools/probe.py live
python tools/probe.py police
```

The final map and how it was found are in
[docs/nfs-mw-2012-detection.md](../docs/nfs-mw-2012-detection.md).
