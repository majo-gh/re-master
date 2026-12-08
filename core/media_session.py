"""Průběh právě hrající skladby ze systémového ovládání médií Windows (SMTC).

Spotify posílá do Windows pozici a délku skladby (stejné údaje ukazuje
panel u ovládání hlasitosti). Používá se jen pro animaci průběhu záznamu.
"""
import sys
import time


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
            for s in mgr.get_sessions():
                if app_hint in (s.source_app_user_model_id or "").lower():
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
