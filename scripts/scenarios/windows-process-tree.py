"""Collect bounded, read-only Windows metadata for an owned browser process tree."""
import ctypes as ct
from ctypes import wintypes as wt
import json
import os
import re
import sys
import time

MAX_DEPTH = 3
MAX_ROWS = 65
TH32CS_SNAPPROCESS = 0x00000002
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
ERROR_NO_MORE_FILES = 18
INVALID_HANDLE_VALUE = ct.c_void_p(-1).value
FILETIME_UNIX_EPOCH = 116444736000000000


class ProcessEntry(ct.Structure):
    _fields_ = [
        ("dwSize", wt.DWORD), ("cntUsage", wt.DWORD), ("th32ProcessID", wt.DWORD),
        ("th32DefaultHeapID", ct.c_size_t), ("th32ModuleID", wt.DWORD),
        ("cntThreads", wt.DWORD), ("th32ParentProcessID", wt.DWORD),
        ("pcPriClassBase", wt.LONG), ("dwFlags", wt.DWORD), ("szExeFile", wt.WCHAR * 260),
    ]


class MemoryCounters(ct.Structure):
    _fields_ = [
        ("cb", wt.DWORD), ("PageFaultCount", wt.DWORD),
        ("PeakWorkingSetSize", ct.c_size_t), ("WorkingSetSize", ct.c_size_t),
        ("QuotaPeakPagedPoolUsage", ct.c_size_t), ("QuotaPagedPoolUsage", ct.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ct.c_size_t), ("QuotaNonPagedPoolUsage", ct.c_size_t),
        ("PagefileUsage", ct.c_size_t), ("PeakPagefileUsage", ct.c_size_t),
    ]


kernel = ct.WinDLL("kernel32", use_last_error=True)


def api(name, result_type, *arg_types):
    function = getattr(kernel, name)
    function.restype = result_type
    function.argtypes = arg_types
    return function


snapshot = api("CreateToolhelp32Snapshot", wt.HANDLE, wt.DWORD, wt.DWORD)
first = api("Process32FirstW", wt.BOOL, wt.HANDLE, ct.POINTER(ProcessEntry))
next_entry = api("Process32NextW", wt.BOOL, wt.HANDLE, ct.POINTER(ProcessEntry))
open_process = api("OpenProcess", wt.HANDLE, wt.DWORD, wt.BOOL, wt.DWORD)
close = api("CloseHandle", wt.BOOL, wt.HANDLE)
times = api("GetProcessTimes", wt.BOOL, wt.HANDLE, *(ct.POINTER(wt.FILETIME),) * 4)
handles = api("GetProcessHandleCount", wt.BOOL, wt.HANDLE, ct.POINTER(wt.DWORD))
memory = api("K32GetProcessMemoryInfo", wt.BOOL, wt.HANDLE, ct.POINTER(MemoryCounters), wt.DWORD)


def processes():
    handle = snapshot(TH32CS_SNAPPROCESS, 0)
    if handle == INVALID_HANDLE_VALUE:
        raise ct.WinError(ct.get_last_error())
    try:
        entries = {}
        entry = ProcessEntry()
        entry.dwSize = ct.sizeof(entry)
        available = first(handle, ct.byref(entry))
        while available:
            entries[entry.th32ProcessID] = (entry.th32ParentProcessID, entry.cntThreads,
                                            os.path.basename(entry.szExeFile))
            available = next_entry(handle, ct.byref(entry))
        error = ct.get_last_error()
        if error != ERROR_NO_MORE_FILES:
            raise ct.WinError(error)
        return entries
    finally:
        close(handle)


def ticks(value):
    return (value.dwHighDateTime << 32) | value.dwLowDateTime


def describe(pid, entry, snapshot_time, parent_start):
    ppid, threads, name = entry
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,64}", name) or "--" in name:
        name = None
    row = dict(pid=pid, ppid=ppid, name=name, threadCount=threads, workingSetBytes=None,
               handleCount=None, userCpuMs=None, kernelCpuMs=None, ageMs=None)
    handle = open_process(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return row, None
    try:
        created, exited, system, user = (wt.FILETIME() for _ in range(4))
        if not times(handle, ct.byref(created), ct.byref(exited), ct.byref(system), ct.byref(user)):
            return row, None
        start = ticks(created)
        # A recycled PID must not contribute another process's live counters.
        if start > snapshot_time or (parent_start is not None and start < parent_start):
            return None, None
        row.update(userCpuMs=ticks(user) // 10000, kernelCpuMs=ticks(system) // 10000,
                   ageMs=(snapshot_time - start) // 10000)
        count = wt.DWORD()
        if handles(handle, ct.byref(count)):
            row["handleCount"] = count.value
        counters = MemoryCounters()
        counters.cb = ct.sizeof(counters)
        if memory(handle, ct.byref(counters), counters.cb):
            row["workingSetBytes"] = counters.WorkingSetSize
        return row, start
    finally:
        close(handle)


def collect(pid, expected_parent):
    # Time before snapshotting bounds PID reuse between enumeration and OpenProcess.
    stamp = time.time_ns() // 100 + FILETIME_UNIX_EPOCH
    entries = processes()
    if pid not in entries:
        return {"found": False, "processes": []}
    parent_pid = entries[pid][0]
    if expected_parent is not None and parent_pid != expected_parent:
        return {"found": True, "processes": [{"pid": pid, "ppid": parent_pid}]}
    root, start = describe(pid, entries[pid], stamp, None)
    if root is None:
        return {"found": False, "processes": []}
    rows, seen, frontier = [root], {pid}, {pid: start}
    for _ in range(MAX_DEPTH):
        following = {}
        for child, entry in entries.items():
            if child in seen or entry[0] not in frontier:
                continue
            seen.add(child)
            row, start = describe(child, entry, stamp, frontier[entry[0]])
            if row is not None:
                rows.append(row)
                following[child] = start
                if len(rows) == MAX_ROWS:
                    return {"found": True, "processes": rows}
        frontier = following
        if not frontier:
            break
    return {"found": True, "processes": rows}


if __name__ == "__main__":
    pid = int(os.environ["FAIRBEAM_OWNED_BROWSER_PID"])
    expected = os.environ.get("FAIRBEAM_EXPECTED_PARENT_PID")
    expected = int(expected) if expected else None
    if not 0 < pid <= 0xffffffff or (expected is not None and not 0 < expected <= 0xffffffff):
        sys.exit(2)
    print(json.dumps(collect(pid, expected), separators=(",", ":")))
