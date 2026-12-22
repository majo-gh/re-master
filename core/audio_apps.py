# SPDX-License-Identifier: GPL-3.0-or-later
"""Aplikace, které právě přehrávají zvuk (pro záznam jen z vybrané aplikace)."""
import os
import sys

# hezčí názvy známých aplikací (podle názvu programu / ID aplikace ve Windows)
NAMES = {"spotify": "Spotify", "chrome": "Google Chrome", "msedge": "Microsoft Edge", "firefox": "Mozilla Firefox",
         "opera": "Opera", "brave": "Brave", "deezer": "Deezer", "tidal": "TIDAL", "applemusic": "Apple Music",
         "itunes": "iTunes", "amazon music": "Amazon Music", "amazonmusic": "Amazon Music", "vlc": "VLC media player",
         "foobar2000": "foobar2000", "aimp": "AIMP", "winamp": "Winamp", "zunemusic": "Windows Media Player",
         "wmplayer": "Windows Media Player", "musicbee": "MusicBee", "youtube music": "YouTube Music"}


def pretty(app_id):
    base = os.path.basename(app_id.replace("!", "\\")).lower()
    base = base.removesuffix(".exe")
    for k, v in NAMES.items():
        if k in base or k in app_id.lower():
            return v
    return os.path.basename(app_id).removesuffix(".exe") or app_id


def exe_of(app_id):
    """Název programu (např. chrome.exe) z ID aplikace ve Windows; u aplikací z Microsoft Store prázdný."""
    b = os.path.basename(app_id)
    return b if b.lower().endswith(".exe") else ""


def list_apps():
    """[dict(name, exe, title)]: aplikace, které hlásí přehrávání do Windows. Mimo Windows prázdný seznam."""
    if sys.platform != "win32":
        return []
    from .media_session import sessions
    out, seen = [], set()
    for s in sessions():
        aid = s["app_id"]
        key = aid.lower()
        if not aid or key in seen:
            continue
        seen.add(key)
        out.append(dict(name=pretty(aid), exe=exe_of(aid) or aid, title=s["title"]))
    return out
