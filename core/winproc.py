# SPDX-License-Identifier: GPL-3.0-or-later
"""Procesy Windows a jejich zvuk: rychlý seznam procesů a hledání procesu, ze kterého se má nahrávat.

Knihovna psutil čte rodiče každého procesu zvlášť a pokaždé kvůli tomu projde všechny spuštěné procesy;
na počítači se stovkami procesů to trvá sekundy. Tady se všechno zjistí jedním dotazem.
"""
import os
import sys


def processes():
    """{pid: (pid rodiče, název programu malými písmeny)} všech spuštěných procesů."""
    if sys.platform != "win32":
        return {}
    import ctypes
    from ctypes import wintypes as w

    class ENTRY(ctypes.Structure):
        _fields_ = [("dwSize", w.DWORD), ("cntUsage", w.DWORD), ("pid", w.DWORD), ("heap", ctypes.c_size_t),
                    ("module", w.DWORD), ("threads", w.DWORD), ("ppid", w.DWORD), ("prio", w.LONG),
                    ("flags", w.DWORD), ("exe", w.WCHAR * 260)]

    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateToolhelp32Snapshot.argtypes, k.CreateToolhelp32Snapshot.restype = [w.DWORD, w.DWORD], w.HANDLE
    k.Process32FirstW.argtypes = k.Process32NextW.argtypes = [w.HANDLE, ctypes.POINTER(ENTRY)]
    k.CloseHandle.argtypes = [w.HANDLE]
    snap = k.CreateToolhelp32Snapshot(0x2, 0)          # TH32CS_SNAPPROCESS
    if snap is None or snap == w.HANDLE(-1).value:
        return {}
    out = {}
    try:
        e = ENTRY(); e.dwSize = ctypes.sizeof(ENTRY)
        ok = k.Process32FirstW(snap, ctypes.byref(e))
        while ok:
            out[e.pid] = (e.ppid, e.exe.lower())
            ok = k.Process32NextW(snap, ctypes.byref(e))
    finally:
        k.CloseHandle(snap)
    return out


def exe_path(pid):
    """Celá cesta programu procesu, nebo prázdný text (systémové procesy ji neprozradí)."""
    import ctypes
    from ctypes import wintypes as w
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.OpenProcess.argtypes, k.OpenProcess.restype = [w.DWORD, w.BOOL, w.DWORD], w.HANDLE
    k.QueryFullProcessImageNameW.argtypes = [w.HANDLE, w.DWORD, w.LPWSTR, ctypes.POINTER(w.DWORD)]
    k.CloseHandle.argtypes = [w.HANDLE]
    h = k.OpenProcess(0x1000, False, pid)              # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return ""
    try:
        n = w.DWORD(32768); buf = ctypes.create_unicode_buffer(n.value)
        return buf.value if k.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)) else ""
    finally:
        k.CloseHandle(h)


def app_pids(exe, procs):
    """Procesy aplikace. exe je název programu (chrome.exe), nebo ID aplikace z Microsoft Store."""
    exe = (exe or "").lower()
    if exe.endswith(".exe"):
        exe = os.path.basename(exe)
        return {pid for pid, (_, name) in procs.items() if name == exe}
    # aplikace z Microsoft Store: program leží ve složce balíčku (WindowsApps\<balíček>_…)
    pkg = exe.split("!")[0].split("_")[0]
    return {pid for pid in procs if pkg in exe_path(pid).lower()} if pkg else set()


def root_of(pid, pids, procs):
    """Hlavní proces: od pid nahoru, dokud je rodič stejná aplikace."""
    seen = set()
    while pid not in seen and pid in procs and procs[pid][0] in pids and procs[pid][0] != pid:
        seen.add(pid)
        pid = procs[pid][0]
    return pid


def audio_sessions():
    """[(pid, hraje, špička 0..1)] zvukových relací na všech zapnutých výstupech (reproduktory, sluchátka…).
    Volat jen z pracovního vlákna, ne z vlákna okna."""
    if sys.platform != "win32":
        return []
    import comtypes
    try:
        comtypes.CoInitializeEx(comtypes.COINIT_MULTITHREADED)
    except OSError:
        pass                                           # vlákno už je připravené
    from comtypes import CLSCTX_ALL, GUID, CoCreateInstance
    from pycaw.api.audiopolicy import IAudioSessionControl2, IAudioSessionManager2
    from pycaw.api.endpointvolume import IAudioMeterInformation
    from pycaw.api.mmdeviceapi import IMMDeviceEnumerator
    out = []
    enum = CoCreateInstance(GUID("{BCDE0395-E52F-467C-8E3D-C4579291692E}"), IMMDeviceEnumerator, CLSCTX_ALL)
    devs = enum.EnumAudioEndpoints(0, 1)               # výstupy (eRender), jen zapnuté (DEVICE_STATE_ACTIVE)
    for i in range(devs.GetCount()):
        try:
            mgr = devs.Item(i).Activate(IAudioSessionManager2._iid_, CLSCTX_ALL, None).QueryInterface(IAudioSessionManager2)
            ses = mgr.GetSessionEnumerator()
            for j in range(ses.GetCount()):
                c = ses.GetSession(j).QueryInterface(IAudioSessionControl2)
                pid, active = c.GetProcessId(), c.GetState() == 1
                peak = 0.0
                try:
                    peak = float(c.QueryInterface(IAudioMeterInformation).GetPeakValue())
                except Exception:
                    pass
                out.append((pid, active, peak))
        except Exception:
            continue                                   # jeden nefunkční výstup nesmí skrýt ostatní
    return out


def find_app(exe):
    """(hlavní procesy, ty z nich, které právě přehrávají zvuk, popis pro záznam o nahrávání).
    První v pořadí je proces, ze kterého se má nahrávat. Místo hrajících je None, když je nejde zjistit."""
    procs = processes()
    pids = app_pids(exe, procs)
    roots = []
    for pid in sorted(pids):
        r = root_of(pid, pids, procs)
        if r not in roots:
            roots.append(r)
    try:
        sessions = [s for s in audio_sessions() if s[0] in pids]
        note, known = "", True
    except Exception as e:  # noqa: BLE001
        sessions, note, known = [], f" (relace nezjištěny: {e})", False
    playing = []
    for pid, active, _ in sorted(sessions, key=lambda s: -s[2]):
        r = root_of(pid, pids, procs)
        if active and r not in playing:
            playing.append(r)
    size = {r: sum(root_of(p, pids, procs) == r for p in pids) for r in roots}
    roots.sort(key=lambda r: (playing.index(r) if r in playing else len(playing), -size[r]))
    info = (f"{exe}: procesů {len(pids)}, hlavní {roots}, hrající {playing}, "
            f"relace {[(p, a, round(k, 3)) for p, a, k in sessions]}{note}")
    return roots, playing if known else None, info
