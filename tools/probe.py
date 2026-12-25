#!/usr/bin/env python3
"""NFS Most Wanted (2012) car data probe (read-only).

Usage:
  python tools/probe.py info
  python tools/probe.py fields
  python tools/probe.py live [--hz N] [--secs S]
  python tools/probe.py police [--hz N] [--secs S]
"""
import argparse
import math
import sys
import time

import mwmem

# Offsets inside the vehicle physics object (NFS13.exe 1.5.0.0), same as
# NFSMW2012DualSenseTriggers.ini [Telemetry].
FIELDS = {
    "Rpm": 0x1F00,
    "Speed": 0xB18,
    "Throttle": 0x1AA0,
    "Gear": 0x1F3C,
    "WheelBase": 0x9FC,
    "WheelSpeed": 0x118,
    "WheelStride": 0x1D0,
    "EngineObject": 0x4B0,
    "EngineIndex": 0x4B4,
    "EngineTable": 0x28,
    "Idle": 0x2C,
    "Redline": 0x38,
}
GAME_MODE_GLOBAL = 0x10EDAD0
VEHICLE_MGR_GLOBAL = 0x10EDB04


def read_car(mem, vb):
    f = lambda off: mem.f32(vb + off)
    rpm = f(FIELDS["Rpm"])
    speed = f(FIELDS["Speed"])
    thr = f(FIELDS["Throttle"])
    raw = mem.i32(vb + FIELDS["Gear"])
    gear = raw + 1 if raw is not None and raw >= 1 else 0
    obj = mem.u32(vb + FIELDS["EngineObject"])
    eidx = mem.u32(vb + FIELDS["EngineIndex"])
    table = mem.u32(obj + FIELDS["EngineTable"]) if obj else None
    idle = mem.f32(table + eidx + FIELDS["Idle"]) if table and eidx is not None else None
    redline = mem.f32(table + eidx + FIELDS["Redline"]) if table and eidx is not None else None
    rim = []
    for i in range(3):
        rim.append(f(FIELDS["WheelBase"] + FIELDS["WheelStride"] * i + FIELDS["WheelSpeed"]))
    denom = max(abs(speed), 1.0) if speed is not None else 1.0
    slip = [(w - speed) / denom if w is not None and speed is not None else float("nan") for w in rim]
    return {
        "rpm": rpm, "speed": speed, "throttle": thr, "gear": gear, "gear_raw": raw,
        "idle": idle, "redline": redline, "rim": rim, "slip": slip,
    }


def print_pursuit(p):
    if not p:
        print("no pursuit state (menu/loading?)")
        return
    def fmt(v, f="{:.1f}"):
        return "?" if v is None else f.format(v)
    print(f"player {p['player_index']}  chase_state {p['chase_state']} (in chase: {p['in_chase']})"
          f"  cops chasing {p['cops_in_chase']}  immobilised {p['cops_immobilised']}"
          f"  heat {fmt(p['heat'], '{:.2f}')}  escape {fmt(p['chance_of_escape'], '{:.2f}')}"
          f"  closest cop idx {p['closest_cop_index']}"
          f"  behind {fmt(p['dist_closest_cop_behind'], '{:.1f}')} m"
          f"  chasing {fmt(p['dist_closest_cop_chasing'], '{:.1f}')} m"
          f"  non-chasing {fmt(p['dist_closest_cop_nonchasing'], '{:.1f}')} m"
          f"  bearing {fmt(p['bearing_to_closest_cop_behind'], '{:.2f}')}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["info", "fields", "live", "police"])
    ap.add_argument("--hz", type=float, default=2.0)
    ap.add_argument("--secs", type=float, default=0.0)
    args = ap.parse_args()

    if args.cmd == "fields":
        print(f"GameModeGlobal=0x{GAME_MODE_GLOBAL:X}")
        print(f"VehicleMgrGlobal=0x{VEHICLE_MGR_GLOBAL:X}")
        print(f"WorldGlobal=0x{mwmem.WORLD_GLOBAL:X}")
        print(f"PlayerStateOff=0x{mwmem.PLAYER_STATE_OFF:X}")
        print(f"PlayerStateStride=0x{mwmem.PLAYER_STATE_STRIDE:X}")
        print(f"DrivingFactsOff=0x{mwmem.DRIVING_FACTS_OFF:X}")
        for k, v in FIELDS.items():
            print(f"{k}=0x{v:X}")
        return

    mem = mwmem.Mem()
    if args.cmd == "info":
        v = mwmem.player_vehicle(mem)
        if not v:
            raise SystemExit("player vehicle not found (menu/loading?)")
        print(f"player {v['idx']}, physics object 0x{v['vb']:08X}")
        c = read_car(mem, v["vb"])
        print(f"speed {c['speed']:.2f} m/s ({c['speed'] * 3.6:.0f} km/h)  rpm {c['rpm']:.0f}"
              f"/{c['redline']:.0f} (idle {c['idle']:.0f})  gear raw {c['gear_raw']} -> {c['gear']}"
              f"  throttle {c['throttle']:.2f}")
        print("rim m/s " + " ".join(f"{w:6.2f}" for w in c["rim"]))
        print("slip    " + " ".join(f"{s:+6.2f}" for s in c["slip"]))
        return

    if args.cmd == "police":
        dt = 1.0 / max(args.hz, 0.5)
        start = time.time()
        try:
            while True:
                mem = mwmem.Mem()
                print_pursuit(mwmem.player_pursuit(mem))
                if args.secs and time.time() - start >= args.secs:
                    break
                time.sleep(dt)
        except KeyboardInterrupt:
            pass
        return

    dt = 1.0 / max(args.hz, 0.5)
    start = time.time()
    try:
        while True:
            mem = mwmem.Mem()
            v = mwmem.player_vehicle(mem)
            if not v:
                print("no car (menu/loading)")
            else:
                c = read_car(mem, v["vb"])
                ok = all(x is not None and math.isfinite(x) for x in [c["rpm"], c["speed"], c["throttle"]])
                if ok:
                    print(f"{c['speed'] * 3.6:6.1f} km/h  rpm {c['rpm']:5.0f}/{c['redline']:.0f}"
                          f"  gear {c['gear']}  thr {c['throttle']:.2f}"
                          f"  slip {c['slip'][0]:+.2f} {c['slip'][1]:+.2f} {c['slip'][2]:+.2f}")
                else:
                    print("car data not sane (transition)")
            if args.secs and time.time() - start >= args.secs:
                break
            time.sleep(dt)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    sys.exit(main())
