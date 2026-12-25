#!/usr/bin/env python3
"""Read-only memory helper for NFS13.exe (Need for Speed: Most Wanted 2012, 32-bit).

Offsets are from the community RE of NFS13.exe 1.5.0.0 (ImageBase 0x400000,
no ASLR), e.g. Hawaii-Revival-Mod's hr_camera.cpp: the player's car entity is
reached through GAME_MODE_GLOBAL and PLAYER_MGR_GLOBAL.
"""
import ctypes
import os
import struct
from ctypes import wintypes as wt

PROC_NAME = os.environ.get("MWMEM_PROC", "NFS13.exe")
k32 = ctypes.WinDLL("kernel32", use_last_error=True)

PROCESS_QUERY_INFORMATION = 0x0400
PROCESS_VM_READ = 0x0010
MEM_COMMIT = 0x1000
PAGE_NOACCESS = 0x01
PAGE_GUARD = 0x100
READABLE = (0x02 | 0x04 | 0x08 | 0x20 | 0x40 | 0x80)
INVALID_HANDLE = ctypes.c_void_p(-1).value


class MEMORY_BASIC_INFORMATION(ctypes.Structure):
    _fields_ = [("BaseAddress", ctypes.c_void_p), ("AllocationBase", ctypes.c_void_p),
                ("AllocationProtect", wt.DWORD), ("PartitionId", wt.WORD),
                ("RegionSize", ctypes.c_size_t), ("State", wt.DWORD),
                ("Protect", wt.DWORD), ("Type", wt.DWORD)]


k32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
k32.OpenProcess.restype = wt.HANDLE
k32.CloseHandle.argtypes = [wt.HANDLE]
k32.ReadProcessMemory.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p,
                                  ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
k32.ReadProcessMemory.restype = wt.BOOL
k32.VirtualQueryEx.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.POINTER(MEMORY_BASIC_INFORMATION), ctypes.c_size_t]
k32.VirtualQueryEx.restype = ctypes.c_size_t
k32.GetExitCodeProcess.argtypes = [wt.HANDLE, ctypes.POINTER(wt.DWORD)]
k32.GetExitCodeProcess.restype = wt.BOOL


def find_pid(name=PROC_NAME):
    import subprocess
    out = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {name}", "/FO", "CSV", "/NH"],
                         capture_output=True, text=True, errors="replace").stdout
    for line in out.splitlines():
        parts = [p.strip('"') for p in line.split('","')]
        if len(parts) > 1 and parts[0].lower() == name.lower():
            return int(parts[1])
    return None


class Mem:
    def __init__(self, name=PROC_NAME):
        pid = find_pid(name)
        if not pid:
            raise SystemExit(f"{name} is not running")
        self.pid = pid
        self.h = k32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, pid)
        if not self.h:
            raise SystemExit(f"OpenProcess failed: {ctypes.get_last_error()} (run elevated?)")

    def read(self, addr, size):
        buf = ctypes.create_string_buffer(size)
        got = ctypes.c_size_t()
        if not k32.ReadProcessMemory(self.h, ctypes.c_void_p(addr), buf, size, ctypes.byref(got)):
            return None
        return buf.raw[:got.value]

    def u32(self, addr):
        b = self.read(addr, 4)
        return struct.unpack("<I", b)[0] if b and len(b) == 4 else None

    def i32(self, addr):
        b = self.read(addr, 4)
        return struct.unpack("<i", b)[0] if b and len(b) == 4 else None

    def f32(self, addr):
        b = self.read(addr, 4)
        return struct.unpack("<f", b)[0] if b and len(b) == 4 else None

    def regions(self, readable_only=True):
        out = []
        addr = 0
        mbi = MEMORY_BASIC_INFORMATION()
        while addr < 0x100000000:
            if not k32.VirtualQueryEx(self.h, ctypes.c_void_p(addr), ctypes.byref(mbi), ctypes.sizeof(mbi)):
                addr += 0x10000
                continue
            base = mbi.BaseAddress or 0
            size = mbi.RegionSize
            if (mbi.State == MEM_COMMIT and not (mbi.Protect & PAGE_NOACCESS) and
                    not (mbi.Protect & PAGE_GUARD) and (mbi.Protect & READABLE)):
                out.append((base, base + size, mbi.Protect, mbi.Type))
            addr = base + size
        return out

    def modules(self):
        import subprocess
        # not needed: exe is at 0x400000 (no ASLR)
        return {}


# ---- known globals (NFS13.exe 1.5.0.0, image base 0x400000)
GAME_MODE_GLOBAL = 0x10EDAD0
PLAYER_MGR_GLOBAL = 0x10EDAE4
PLAYER_BASE_OFF = 0x3050
PLAYER_STRIDE = 0x1C40
ENTITY_TRANSFORM_OFF = 0xE0


VEHICLE_MGR_GLOBAL = 0x10EDB04
VEHICLE_ID_OFF = 0x55C48
VEHICLE_ARRAY_OFF = 0x53220

# ---- police / pursuit map (REA static analysis of NFS13.exe 1.5.0.0)
# The same world pointer is reached through GAME_MODE_GLOBAL+8 and 0x1177868.
WORLD_GLOBAL = 0x1177868
PLAYER_STATE_OFF = 0x2F410      # world + 0x2F410 -> per-player state array
PLAYER_STATE_STRIDE = 0x8B0
PLAYER_STATE_HEAT_OFF = 0x3E8   # v1 + player_idx * 0x7F0 + 0x3E8
PLAYER_STRIDE_V1 = 0x7F0
PLAYER_INDEX_OFF = 0xA6B4       # v1 + 0xA6B4 -> local player index
STATE_HEAT_CHASE = 0x89C        # 0 none, 1 chase, 3 cooldown
STATE_COPS_IN_CHASE = 0x88C
STATE_COPS_IMMOBILISED = 0x890
STATE_CHANCE_OF_ESCAPE = 0x870
DRIVING_FACTS_OFF = 0x24F70     # world + 0x24F70 -> DrivingFactsManager
FACTS_CLOSEST_COP = 0x694       # race-car index of the closest cop (-1 none)
FACTS_CLOSEST_COP_BEHIND = 0x698
FACTS_BEARING_COP_BEHIND = 0x6A0
FACTS_DIST_COP_BEHIND = 0x6A4
FACTS_DIST_COP_CHASING = 0x6A8
FACTS_DIST_COP_NONCHASING = 0x6AC
FACTS_RACE_CARS = 0x6C0


def player_vehicle(mem):
    """Player's vehicle physics object (the base the plugin reads fields from)."""
    gm = mem.u32(GAME_MODE_GLOBAL)
    if not gm:
        return None
    game = mem.u32(gm + 8)
    if not game:
        return None
    v1 = mem.u32(game + 0x2F3DC)
    if not v1:
        return None
    slot = mem.u32(v1 + 0xA6B4)
    if slot is None or slot >= 32:
        return None
    idx = mem.u32(v1 + 0x10 + slot * 0x7F0 + 0xA0)
    if idx is None or idx >= 32:
        return None
    a = mem.u32(VEHICLE_MGR_GLOBAL)
    if not a:
        return None
    mgr = mem.u32(a + 4)
    if not mgr:
        return None
    vid = mem.u32(mgr + VEHICLE_ID_OFF + idx * 4)
    if vid is None or vid > 0xFFFF:
        return None
    arr = mem.u32(mgr + VEHICLE_ARRAY_OFF)
    if not arr:
        return None
    vb = mem.u32(arr + vid * 8 + 4)
    if not vb or vb < 0x10000:
        return None
    return {"gm": gm, "game": game, "v1": v1, "slot": slot, "idx": idx, "mgr": mgr, "vid": vid, "vb": vb}


def player_pursuit(mem):
    """Read the local player's police/pursuit state.

    Offsets come from the Player and DrivingFactsManager keyscope getters in
    the decrypted NFS13.exe image (32-bit, base 0x400000, v1.5.0.0).
    """
    gm = mem.u32(GAME_MODE_GLOBAL)
    if not gm:
        return None
    world = mem.u32(gm + 8)
    if not world:
        return None
    v1 = mem.u32(world + 0x2F3DC)
    if not v1:
        return None
    pidx = mem.u32(v1 + PLAYER_INDEX_OFF)
    if pidx is None or pidx >= 32:
        return None
    state = mem.u32(world + PLAYER_STATE_OFF)
    if not state:
        return None
    base = state + pidx * PLAYER_STATE_STRIDE
    facts = world + DRIVING_FACTS_OFF

    def i32(off):
        return mem.i32(base + off)

    def f32(off):
        return mem.f32(base + off)

    def fact(off):
        return mem.i32(facts + off)

    def factf(off):
        return mem.f32(facts + off)

    chase_state = i32(STATE_HEAT_CHASE)
    return {
        "world": world,
        "player_index": pidx,
        "state_base": base,
        "chase_state": chase_state,
        "in_chase": chase_state == 1,
        "has_chase_started": chase_state not in (None, 0),
        "cops_in_chase": i32(STATE_COPS_IN_CHASE),
        "cops_immobilised": i32(STATE_COPS_IMMOBILISED),
        "chance_of_escape": f32(STATE_CHANCE_OF_ESCAPE),
        "heat": mem.f32(v1 + pidx * PLAYER_STRIDE_V1 + PLAYER_STATE_HEAT_OFF),
        "closest_cop_index": fact(FACTS_CLOSEST_COP),
        "closest_cop_behind_index": fact(FACTS_CLOSEST_COP_BEHIND),
        "bearing_to_closest_cop_behind": factf(FACTS_BEARING_COP_BEHIND),
        "dist_closest_cop_behind": factf(FACTS_DIST_COP_BEHIND),
        "dist_closest_cop_chasing": factf(FACTS_DIST_COP_CHASING),
        "dist_closest_cop_nonchasing": factf(FACTS_DIST_COP_NONCHASING),
        "race_cars": mem.u32(facts + FACTS_RACE_CARS),
    }


def player_entity(mem):
    gm = mem.u32(GAME_MODE_GLOBAL)
    if not gm:
        return None
    game = mem.u32(gm + 8)
    if not game:
        return None
    v1 = mem.u32(game + 0x2F3DC)
    if not v1:
        return None
    slot = mem.u32(v1 + 0xA6B4)
    if slot is None or slot >= 32:
        return None
    idx = mem.u32(v1 + 0x10 + slot * 0x7F0 + 0xA0)
    if idx is None or idx >= 32:
        return None
    pm = mem.u32(PLAYER_MGR_GLOBAL)
    if not pm:
        return None
    base = mem.u32(pm + 4)
    if not base:
        return None
    ent = base + PLAYER_BASE_OFF + idx * PLAYER_STRIDE
    return {"gm": gm, "game": game, "v1": v1, "slot": slot, "idx": idx, "pm": pm, "base": base, "ent": ent}
