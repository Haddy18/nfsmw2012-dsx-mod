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
