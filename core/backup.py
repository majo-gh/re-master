# SPDX-License-Identifier: GPL-3.0-or-later
"""Remasterované skladby: značka v souboru (metadata), zálohy původních skladeb a historie remasteringu.

* Do remasterovaného souboru se zapíše značka REMASTERED (datum), REMASTER_SOURCE (původní skladba)
  a případně REMASTER_BACKUP (záloha původní skladby). Podle ní aplikace pozná remasterovanou skladbu
  i po přesunu nebo přejmenování a umí ji vrátit do původní podoby.
* Zálohy se ukládají do zvolené složky; aplikace si vede jejich seznam (soubor .remaster-zalohy.json
  ve složce záloh) a maže jen soubory z tohoto seznamu – nikdy nic jiného, co ve složce je.
* Historie: které původní skladby už byly remasterované (pro upozornění při jejich dalším přidání).
"""
import datetime
import json
import os
import shutil

INDEX = ".remaster-zalohy.json"
HIST_MAX = 3000


def _key(p):
    return os.path.normcase(os.path.normpath(p)) if p else p


# --------------------------------------------------------------------- značka v souboru
def write_mark(path, source, backup=None):
    """Zapíše do remasterovaného souboru značku (FLAC: Vorbis comment, MP3: TXXX)."""
    from mutagen import File
    vals = {"REMASTERED": datetime.date.today().isoformat(), "REMASTER_SOURCE": source or ""}
    if backup:
        vals["REMASTER_BACKUP"] = backup
    ext = os.path.splitext(path)[1].lower()
    try:
        if ext == ".mp3":
            from mutagen.id3 import ID3, TXXX, ID3NoHeaderError
            try:
                t = ID3(path)
            except ID3NoHeaderError:
                t = ID3()
            for k in ("REMASTERED", "REMASTER_SOURCE", "REMASTER_BACKUP"):
                t.delall(f"TXXX:{k}")
            for k, v in vals.items():
                t.add(TXXX(encoding=3, desc=k, text=[v]))
            t.save(path)
        else:
            f = File(path)
            if f is None:
                return False
            if f.tags is None:
                f.add_tags()
            for k in ("REMASTERED", "REMASTER_SOURCE", "REMASTER_BACKUP"):
                if k in f.tags:
                    del f.tags[k]
            for k, v in vals.items():
                f.tags[k] = v
            f.save()
        return True
    except Exception:
        return False


def read_mark(path):
    """Značka remasteringu ze souboru: dict(date, source, backup) nebo None."""
    from mutagen import File
    try:
        ext = os.path.splitext(path)[1].lower()
        if ext == ".mp3":
            from mutagen.id3 import ID3
            t = ID3(path)
            g = lambda k: (t.getall(f"TXXX:{k}") or [None])[0]
            d = g("REMASTERED")
            if d is None:
                return None
            val = lambda fr: str(fr.text[0]) if fr is not None and fr.text else ""
            return dict(date=val(d), source=val(g("REMASTER_SOURCE")), backup=val(g("REMASTER_BACKUP")))
        f = File(path)
        if f is None or not f.tags:
            return None
        g = lambda k: (f.tags.get(k) or [""])[0] if hasattr(f.tags, "get") else ""
        d = g("REMASTERED")
        if not d:
            return None
        return dict(date=d, source=g("REMASTER_SOURCE"), backup=g("REMASTER_BACKUP"))
    except Exception:
        return None


def clear_mark(path):
    from mutagen import File
    try:
        if os.path.splitext(path)[1].lower() == ".mp3":
            from mutagen.id3 import ID3
            t = ID3(path)
            for k in ("REMASTERED", "REMASTER_SOURCE", "REMASTER_BACKUP"):
                t.delall(f"TXXX:{k}")
            t.save(path)
            return
        f = File(path)
        if f is not None and f.tags:
            for k in ("REMASTERED", "REMASTER_SOURCE", "REMASTER_BACKUP"):
                if k in f.tags:
                    del f.tags[k]
            f.save()
    except Exception:
        pass


def original_of(mark):
    """Kde vzít původní skladbu: záloha, jinak původní soubor (pokud ještě existuje)."""
    if not mark:
        return None
    for p in (mark.get("backup"), mark.get("source")):
        if p and os.path.isfile(p):
            return p
    return None


# --------------------------------------------------------------------- zálohy
def _index_path(folder):
    return os.path.join(folder, INDEX)


def _load(folder):
    try:
        with open(_index_path(folder), encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, list) else []
    except (OSError, ValueError):
        return []


def _save(folder, items):
    try:
        os.makedirs(folder, exist_ok=True)
        with open(_index_path(folder), "w", encoding="utf-8") as f:
            json.dump(items, f, ensure_ascii=False, indent=1)
    except OSError:
        pass


def run_name(root):
    """Název podsložky záloh pro jedno spuštění remasteringu: datum a čas („2026-12-23 00-08-15“)."""
    base = name = datetime.datetime.now().strftime("%Y-%m-%d %H-%M-%S")
    i = 2
    while os.path.exists(os.path.join(root, name)):
        name = f"{base} ({i})"; i += 1
    return name


def make_backup(src, root, run=""):
    """Zkopíruje původní skladbu do složky záloh, do podsložky `run` (viz run_name). Vrací cestu zálohy."""
    folder = os.path.join(root, run) if run else root
    os.makedirs(folder, exist_ok=True)
    items = _load(root)
    name = os.path.basename(src)
    stem, ext = os.path.splitext(name)
    dst, i = os.path.join(folder, name), 2
    while os.path.exists(dst):
        dst = os.path.join(folder, f"{stem} ({i}){ext}"); i += 1
    shutil.copyfile(src, dst)
    items.append(dict(file=os.path.relpath(dst, root), source=src, date=datetime.datetime.now().isoformat(timespec="seconds")))
    _save(root, items)
    return dst


def source_of(path):
    """Původní umístění skladby, jejíž záloha je soubor `path` (None = není to záloha z této aplikace)."""
    d = os.path.dirname(path)
    for root in (d, os.path.dirname(d)):              # starší zálohy leží přímo ve složce, nové v podsložce
        for it in _load(root):
            if _key(os.path.join(root, it.get("file", ""))) == _key(path):
                return it.get("source")
    return None


def usage(folder):
    """(počet záloh, velikost v bajtech) – jen zálohy, které vytvořila aplikace."""
    n = size = 0
    for it in _load(folder):
        p = os.path.join(folder, it.get("file", ""))
        if os.path.isfile(p):
            n += 1
            size += os.path.getsize(p)
    return n, size


def delete_backups(folder, older_than_days=None):
    """Smaže zálohy (všechny, nebo jen starší než N dní). Vrací počet smazaných."""
    items, keep, n = _load(folder), [], 0
    limit = None
    if older_than_days is not None:
        limit = datetime.datetime.now() - datetime.timedelta(days=older_than_days)
    for it in items:
        p = os.path.join(folder, it.get("file", ""))
        try:
            when = datetime.datetime.fromisoformat(it.get("date", ""))
        except ValueError:
            when = None
        if limit is not None and when is not None and when > limit:
            keep.append(it)
            continue
        try:
            if os.path.isfile(p):
                os.remove(p)
            n += 1
            sub = os.path.dirname(p)
            if _key(sub) != _key(folder) and os.path.isdir(sub) and not os.listdir(sub):
                os.rmdir(sub)                          # prázdná podsložka s datem
        except OSError:
            keep.append(it)
    _save(folder, keep)
    return n


def fmt_size(b):
    if b >= 1e9:
        return f"{b / 1e9:.1f} GB".replace(".", ",")
    if b >= 1e6:
        return f"{b / 1e6:.0f} MB"
    return f"{b / 1e3:.0f} kB"


# --------------------------------------------------------------------- historie
def history_add(settings, src, dst, lead=None, gain=None):
    """lead = oříznuté ticho na začátku (s), gain = o kolik dB je remasterovaná hlasitější (porovnání v přehrávači)."""
    h = history(settings)
    h[_key(src)] = [datetime.date.today().isoformat(), dst] + ([lead, gain] if gain is not None else [])
    if len(h) > HIST_MAX:
        for k in list(h)[: len(h) - HIST_MAX]:
            del h[k]
    settings.setValue("rm/history", json.dumps(h, ensure_ascii=False))


def history(settings):
    try:
        h = json.loads(settings.value("rm/history", "{}") or "{}")
        return h if isinstance(h, dict) else {}
    except ValueError:
        return {}


def history_of(settings, src):
    return history(settings).get(_key(src))


def history_renamed(settings, moved):
    """Remasterované soubory dostaly nový název {stará cesta: nová} – historie na ně ukazuje dál."""
    h, moved, hit = history(settings), {_key(a): b for a, b in moved.items()}, False
    for v in h.values():
        if _key(v[1]) in moved:
            v[1] = moved[_key(v[1])]; hit = True
    if hit:
        settings.setValue("rm/history", json.dumps(h, ensure_ascii=False))


def history_remove(settings, src):
    """Skladba vrácená do původní podoby už neplatí za remasterovanou."""
    h = history(settings)
    if h.pop(_key(src), None) is not None:
        settings.setValue("rm/history", json.dumps(h, ensure_ascii=False))
