# SPDX-License-Identifier: GPL-3.0-or-later
"""Obal alba z internetu: hledání v databázi MusicBrainz, obrázky z Cover Art Archive.

Obě služby jsou zdarma a bez registrace. MusicBrainz žádá aplikace o vlastní User-Agent
a nejvýš jeden dotaz za sekundu – hledání proto běží jen na pokyn uživatele.
"""
import json
import urllib.parse
import urllib.request

UA = "ReMaster-audio/1.17 ( https://github.com/majo-gh/re-master )"
MB = "https://musicbrainz.org/ws/2/release-group/"
CAA = "https://coverartarchive.org/release-group/{id}/{size}"


def _get(url, timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def _q(text):
    """Text do vyhledávacího dotazu Lucene (uvozovky a zpětná lomítka escapovaná)."""
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def search(album, artist="", limit=12):
    """Alba (release group) podle názvu a interpreta: [{id, title, artist, year, type}]."""
    parts = []
    if album.strip():
        parts.append("releasegroup:" + _q(album.strip()))
    if artist.strip():
        parts.append("artist:" + _q(artist.strip()))
    if not parts:
        return []
    url = MB + "?" + urllib.parse.urlencode({"query": " AND ".join(parts), "fmt": "json", "limit": limit})
    data = json.loads(_get(url).decode("utf-8"))
    out = []
    for g in data.get("release-groups", []):
        credit = g.get("artist-credit") or []
        name = "".join(c.get("name", "") + c.get("joinphrase", "") for c in credit)
        out.append(dict(id=g.get("id", ""), title=g.get("title", ""), artist=name,
                        year=(g.get("first-release-date") or "")[:4], type=g.get("primary-type") or ""))
    return out


def image(group_id, size="250"):
    """Přední obal alba jako bytes (JPEG), nebo None, když ho archiv nemá. size: 250, 500, 1200."""
    try:
        return _get(CAA.format(id=group_id, size=f"front-{size}"), timeout=20)
    except Exception:
        return None
