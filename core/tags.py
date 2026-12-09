"""Čtení a zápis tagů (FLAC, MP3, M4A, OGG) včetně obalu alba."""
import os
import re

TAG_EXT = (".flac", ".mp3", ".m4a", ".ogg")


def read(path):
    """Vrátí dict: title, artist, album, albumartist, date, genre, tracknumber (int nebo None), cover (bytes nebo None)."""
    from mutagen import File
    d = dict(title=os.path.splitext(os.path.basename(path))[0], artist="", album="", albumartist="",
             date="", genre="", tracknumber=None, cover=None)
    try:
        t = File(path, easy=True)
        if t is not None and t.tags:
            g = lambda k: (t.tags.get(k) or [""])[0]
            d.update(title=g("title") or d["title"], artist=g("artist"), album=g("album"),
                     albumartist=g("albumartist"), date=g("date"), genre=g("genre"))
            m = re.match(r"\s*(\d+)", g("tracknumber"))
            d["tracknumber"] = int(m.group(1)) if m else None
    except Exception:
        pass
    d["cover"] = read_cover(path)
    return d


def read_cover(path):
    ext = os.path.splitext(path)[1].lower()
    try:
        if ext == ".flac":
            from mutagen.flac import FLAC
            pics = FLAC(path).pictures
            return pics[0].data if pics else None
        if ext == ".mp3":
            from mutagen.id3 import ID3
            for k, v in ID3(path).items():
                if k.startswith("APIC"):
                    return v.data
        if ext == ".m4a":
            from mutagen.mp4 import MP4
            c = (MP4(path).tags or {}).get("covr")
            return bytes(c[0]) if c else None
    except Exception:
        pass
    return None


def _mime(data):
    return "image/png" if data[:8] == b"\x89PNG\r\n\x1a\n" else "image/jpeg"


def write(path, d, total=None, cover=None, remove_cover=False):
    """Zapíše tagy. d: title, artist, album, albumartist, date, genre, tracknumber.
    cover: bytes obrázku (JPG/PNG) nebo None = obal neměnit; remove_cover=True obal odstraní."""
    from mutagen import File
    ext = os.path.splitext(path)[1].lower()
    if ext not in TAG_EXT:
        raise ValueError("WAV")
    t = File(path, easy=True)
    if t.tags is None:
        t.add_tags()
    for k in ("title", "artist", "album", "albumartist", "date", "genre"):
        v = (d.get(k) or "").strip()
        if v:
            t.tags[k] = [v]
        elif k in t.tags:
            del t.tags[k]
    if d.get("tracknumber"):
        t.tags["tracknumber"] = [f"{d['tracknumber']}/{total}" if total else str(d["tracknumber"])]
    t.save()
    if cover is None and not remove_cover:
        return
    if ext == ".flac":
        from mutagen.flac import FLAC, Picture
        f = FLAC(path); f.clear_pictures()
        if cover:
            pic = Picture(); pic.type = 3; pic.mime = _mime(cover); pic.data = cover
            f.add_picture(pic)
        f.save()
    elif ext == ".mp3":
        from mutagen.id3 import ID3, APIC
        f = ID3(path); f.delall("APIC")
        if cover:
            f.add(APIC(encoding=3, mime=_mime(cover), type=3, desc="Cover", data=cover))
        f.save()
    elif ext == ".m4a":
        from mutagen.mp4 import MP4, MP4Cover
        f = MP4(path)
        if cover:
            fmt = MP4Cover.FORMAT_PNG if _mime(cover) == "image/png" else MP4Cover.FORMAT_JPEG
            f.tags["covr"] = [MP4Cover(cover, imageformat=fmt)]
        elif f.tags and "covr" in f.tags:
            del f.tags["covr"]
        f.save()


def safe_name(s):
    s = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", s).strip().rstrip(".")
    return s or "Skladba"


# značky ve vzoru názvu souboru (česky i anglicky) -> klíč tagu
TOKENS = {"číslo": "tracknumber", "number": "tracknumber", "název": "title", "title": "title",
          "interpret": "artist", "artist": "artist", "album": "album",
          "interpret alba": "albumartist", "album artist": "albumartist",
          "rok": "date", "year": "date", "žánr": "genre", "genre": "genre",
          # slovenština, němčina, polština
          "názov": "title", "interpret albumu": "albumartist", "žáner": "genre",
          "nummer": "tracknumber", "titel": "title", "albuminterpret": "albumartist", "jahr": "date",
          "numer": "tracknumber", "tytuł": "title", "wykonawca": "artist", "wykonawca albumu": "albumartist",
          "gatunek": "genre"}
DEFAULT_PATTERN = "<číslo>. <název>"


def render_name(pattern, d):
    """Název souboru (bez přípony) podle vzoru, např. „<číslo>. <název> - <interpret>“."""
    def val(m):
        key = TOKENS.get(m.group(1).strip().lower())
        if key is None:
            return m.group(0)
        v = d.get(key)
        if key == "tracknumber":
            return f"{int(v):02d}" if v else ""
        return re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", str(v)).strip() if v else ""
    name = re.sub(r"<([^<>]+)>", val, pattern or DEFAULT_PATTERN)
    name = re.sub(r"\(\s*\)|\[\s*\]", "", name)               # prázdné závorky u chybějících tagů
    name = re.sub(r"\s{2,}", " ", name)
    name = re.sub(r"^[\s\-–.,_]+|[\s\-–,_]+$", "", name)   # oddělovače u prázdných tagů na krajích
    return safe_name(name)


def rename(path, d, pattern=DEFAULT_PATTERN):
    """Přejmenuje soubor ve stejné složce podle vzoru. Vrací novou cestu."""
    ext = os.path.splitext(path)[1]
    new = os.path.join(os.path.dirname(path), render_name(pattern, d) + ext)
    if os.path.normcase(os.path.abspath(new)) == os.path.normcase(os.path.abspath(path)):
        return path
    base, i = new, 2
    while os.path.exists(new):
        new = f"{os.path.splitext(base)[0]} ({i}){ext}"; i += 1
    os.rename(path, new)
    return new


def clear(path):
    """Smaže ze souboru všechny tagy včetně obalu."""
    from mutagen import File
    ext = os.path.splitext(path)[1].lower()
    if ext not in TAG_EXT:
        raise ValueError("WAV")
    f = File(path)
    if ext == ".flac":
        f.clear_pictures()
    f.delete()
    if ext == ".flac":
        f.save()
