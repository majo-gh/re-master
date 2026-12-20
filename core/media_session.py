# SPDX-License-Identifier: GPL-3.0-or-later
"""Informace o přehrávání ze systémového ovládání médií Windows (SMTC).

Přehrávací aplikace (Spotify, Deezer, Apple Music, prohlížeče…) posílají do Windows
interpreta, název, pozici a délku skladby – stejné údaje ukazuje panel u ovládání
hlasitosti. Používá se pro názvy skladeb, dělení záznamu a animaci průběhu.
"""
import sys


def _hint(app_hint):
    return (app_hint or "").lower().removesuffix(".exe")


def _pick(mgr, app_hint):
    """Relace dané aplikace (podle části jejího ID), nebo aktuální relace, když app_hint chybí."""
    h = _hint(app_hint)
    if not h:
        return mgr.get_current_session()
    for s in mgr.get_sessions():
        if h in (s.source_app_user_model_id or "").lower():
            return s
    return None


AD_WORDS = {"advertisement", "advert", "reklama", "werbung", "reklame", "publicité", "anuncio", "pubblicità"}


def is_ad(artist, title):
    """Reklama podle údajů, které aplikace posílá do Windows (název nebo interpret je jen „Advertisement“ apod.)."""
    a, t = (artist or "").strip().casefold(), (title or "").strip().casefold()
    return t in AD_WORDS or a in AD_WORDS


def now_playing(app_hint=None):
    """(interpret, název) právě hrající skladby; None = pozastaveno / nic nehraje; False = aplikace nehraje přes Windows."""
    if sys.platform != "win32":
        return False
    try:
        import asyncio
        from winrt.windows.media.control import (
            GlobalSystemMediaTransportControlsSessionManager as Manager,
            GlobalSystemMediaTransportControlsSessionPlaybackStatus as Status,
        )

        async def query():
            mgr = await Manager.request_async()
            s = _pick(mgr, app_hint)
            if s is None:
                return False
            if s.get_playback_info().playback_status != Status.PLAYING:
                return None
            p = await s.try_get_media_properties_async()
            title = (p.title or "").strip()
            artist = (p.artist or p.album_artist or "").strip()
            if not title:
                return None
            if not artist and " - " in title:          # např. YouTube: „Interpret - Název“
                artist, title = [t.strip() for t in title.split(" - ", 1)]
            if is_ad(artist, title):
                return "ad"
            return (artist, title)

        return asyncio.run(query())
    except Exception:
        return False


def sessions():
    """[dict(app_id, title)] všech aplikací, které hlásí přehrávání do Windows."""
    if sys.platform != "win32":
        return []
    try:
        import asyncio
        from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager as Manager

        async def query():
            mgr = await Manager.request_async()
            out = []
            for s in mgr.get_sessions():
                t = ""
                try:
                    p = await s.try_get_media_properties_async()
                    t = " – ".join(x for x in ((p.artist or "").strip(), (p.title or "").strip()) if x)
                except Exception:
                    pass
                out.append(dict(app_id=s.source_app_user_model_id or "", title=t))
            return out

        return asyncio.run(query())
    except Exception:
        return []


def track_progress(app_hint="spotify"):
    """Vrátí (pozice_s, délka_s) aktuální skladby, nebo None, když údaj není k dispozici."""
    if sys.platform != "win32":
        return None
    try:
        import asyncio
        from datetime import datetime, timezone
        from winrt.windows.media.control import (
            GlobalSystemMediaTransportControlsSessionManager as Manager,
            GlobalSystemMediaTransportControlsSessionPlaybackStatus as Status,
        )

        async def query():
            mgr = await Manager.request_async()
            for s in [_pick(mgr, app_hint)]:
                if s is not None:
                    tl = s.get_timeline_properties()
                    pos = tl.position.total_seconds()
                    end = tl.end_time.total_seconds()
                    playing = s.get_playback_info().playback_status == Status.PLAYING
                    if playing and tl.last_updated_time:
                        lu = tl.last_updated_time
                        if lu.tzinfo is None:
                            lu = lu.replace(tzinfo=timezone.utc)
                        pos += max(0.0, (datetime.now(timezone.utc) - lu).total_seconds())
                    return (min(pos, end), end) if end > 0 else None
            return None

        return asyncio.run(query())
    except Exception:
        return None
