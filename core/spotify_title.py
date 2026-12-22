# SPDX-License-Identifier: GPL-3.0-or-later
"""Čtení názvu právě hrající skladby z titulku okna aplikace Spotify (Windows).

Spotify zobrazuje v titulku okna „Interpret - Název“, když hraje,
a „Spotify“ / „Spotify Premium“ / „Spotify Free“, když je pozastaveno.
"""
import ctypes
import sys
import time

IGNORED = {"", "GDI+ Window", "Default IME", "MSCTFIME UI", "Spotify Helper"}


_pids, _pids_at = set(), None      # procesy Spotify a kdy byly zjištěny


def _spotify_pids():
    """Titulek se při záznamu čte 10× za sekundu, seznam procesů stačí obnovit jednou za sekundu."""
    global _pids, _pids_at
    if _pids_at is None or time.monotonic() - _pids_at > 1.0:
        from .winproc import app_pids, processes
        _pids, _pids_at = app_pids("spotify.exe", processes()), time.monotonic()
    return _pids


def _spotify_titles():
    if sys.platform != "win32":
        return []
    pids = _spotify_pids()
    if not pids:
        return []
    user32 = ctypes.windll.user32
    titles = []
    EnumWindowsProc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

    def cb(hwnd, _):
        pid = ctypes.c_ulong()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value in pids:
            n = user32.GetWindowTextLengthW(hwnd)
            if n > 0:
                buf = ctypes.create_unicode_buffer(n + 1)
                user32.GetWindowTextW(hwnd, buf, n + 1)
                t = buf.value.strip()
                if t not in IGNORED:
                    titles.append(t)
        return True

    user32.EnumWindows(EnumWindowsProc(cb), 0)
    return titles


AD = "ad"      # hraje reklama (Spotify Free)


def parse_title(t):
    """Vrátí (interpret, název), AD (reklama) nebo None, pokud nehraje hudba."""
    if t in ("Advertisement", "Reklama"):
        return AD
    if not t or t.startswith("Spotify") or " - " not in t:
        return None
    artist, title = t.split(" - ", 1)
    artist, title = artist.strip(), title.strip()
    if not artist or not title:
        return None
    return artist, title


def current_track():
    """(interpret, název), None (pozastaveno/reklama) nebo False (Spotify neběží)."""
    titles = _spotify_titles()
    if not titles:
        return False
    ad = False
    for t in titles:
        r = parse_title(t)
        if r == AD:
            ad = True
        elif r:
            return r
    if ad:
        return AD
    return None
