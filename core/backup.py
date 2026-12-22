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
def write_mark(path, source, backup=None, date=None):
    """Zapíše do remasterovaného souboru značku (FLAC: Vorbis comment, MP3: TXXX)."""
    from mutagen import File
    vals = {"REMASTERED": date or datetime.date.today().isoformat(), "REMASTER_SOURCE": source or ""}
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


def origin_of(path):
    """Která skladba to je: cesta první původní skladby pro původní soubor, jeho zálohu i remasterovanou verzi."""
    p, seen = path, set()
    while p and _key(p) not in seen:
        seen.add(_key(p))
        mark = read_mark(p)
        up = mark.get("source") if mark else source_of(p)
        if not up:
            break
        p = up
    return p


def outputs_in(folder):
    """Remasterované soubory ve složce podle skladby: {klíč původní skladby: [cesty]}."""
    out = {}
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        return out
    for n in names:
        p = os.path.join(folder, n)
        if n.lower().endswith((".flac", ".mp3")) and read_mark(p):
            out.setdefault(_key(origin_of(p)), []).append(p)
    return out


def same_audio(a, b):
    """Je v obou souborech tentýž zvuk (tagy se můžou lišit)? Třeba skladba vrácená do původní podoby."""
    try:
        if os.path.splitext(a)[1].lower() != os.path.splitext(b)[1].lower():
            return False
        if a.lower().endswith(".flac"):
            from mutagen.flac import FLAC
            x, y = FLAC(a).info, FLAC(b).info
            return bool(x.md5_signature) and (x.md5_signature, x.total_samples) == (y.md5_signature, y.total_samples)
        n = min(os.path.getsize(a), os.path.getsize(b), 512 * 1024)
        if n < 64 * 1024:
            return False
        tails = []
        for p in (a, b):
            with open(p, "rb") as f:
                f.seek(-n // 2, os.SEEK_END)          # konec souboru: tagy na začátku nevadí
                tails.append(f.read())
        return tails[0] == tails[1]
    except Exception:
        return False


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
    # výstupy téže skladby v jiných složkách zůstanou v historii také – vrátit jdou všechny
    older = [d for d in outputs_of(h.get(_key(src))) if _key(d) != _key(dst) and os.path.isfile(d)]
    h[_key(src)] = [datetime.date.today().isoformat(), dst, lead, gain, older]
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


def outputs_of(entry):
    """Všechny remasterované soubory ze záznamu historie, nejnovější první."""
    if not entry:
        return []
    return [entry[1]] + (list(entry[4]) if len(entry) > 4 else [])


def history_renamed(settings, moved):
    """Soubory dostaly nový název {stará cesta: nová} – historie i značky v remasterovaných souborech sedí dál."""
    h, moved, hit = history(settings), {_key(a): b for a, b in moved.items()}, False
    for v in h.values():
        if _key(v[1]) in moved:
            v[1] = moved[_key(v[1])]; hit = True
        if len(v) > 4 and any(_key(d) in moved for d in v[4]):
            v[4] = [moved.get(_key(d), d) for d in v[4]]; hit = True
    for k in [k for k in h if k in moved]:            # přejmenovaná původní skladba
        v = h.pop(k); h[_key(moved[k])] = v; hit = True
        for d in outputs_of(v):
            mark = read_mark(d) if os.path.isfile(d) else None
            if mark:
                write_mark(d, moved[k], mark["backup"] or None, mark["date"])
    if hit:
        settings.setValue("rm/history", json.dumps(h, ensure_ascii=False))


def history_remove(settings, src):
    """Skladba vrácená do původní podoby už neplatí za remasterovanou."""
    h = history(settings)
    if h.pop(_key(src), None) is not None:
        settings.setValue("rm/history", json.dumps(h, ensure_ascii=False))
