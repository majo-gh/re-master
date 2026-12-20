# SPDX-License-Identifier: GPL-3.0-or-later
"""MP3 disk: příprava MP3 souborů a vypálení datového CD/DVD přes IMAPI2 (součást Windows)."""
import os
import shutil

from .i18n import tr


def _clean(s):
    from .tags import safe_name
    return safe_name(s or "").strip()


def plan(tracks, folders=True):
    """Kam se která skladba na disku uloží: [(zdroj, relativní cesta .mp3, tagy)]."""
    from . import tags
    out, counter = [], {}
    info = [tags.read(t["path"]) for t in tracks]
    artists = {}                                   # album -> interpreti (pro alba bez „interpreta alba“)
    for t, d in zip(tracks, info):
        artists.setdefault(d["album"], set()).add(t.get("artist") or d["artist"])
    for i, (t, d) in enumerate(zip(tracks, info), 1):
        title = t.get("title") or d["title"]
        artist = t.get("artist") or d["artist"]
        if folders:
            same = artists.get(d["album"], set())
            aa = d["albumartist"] or (artist if len(same) == 1 or not d["album"] else tr("Různí interpreti")) or tr("Různí interpreti")
            album = d["album"] or tr("Bez alba")
            folder = _clean(f"{aa} – {album}")
            counter[folder] = counter.get(folder, 0) + 1
            no = d["tracknumber"] or counter[folder]
            rel = os.path.join(folder, f"{no:02d}. {_clean(title)}.mp3")
        else:
            rel = f"{i:02d}. {_clean(artist)} - {_clean(title)}.mp3" if artist else f"{i:02d}. {_clean(title)}.mp3"
        out.append((t["path"], rel, d))
    return out


def prepare(tracks, stage, kbps=320, folders=True, log=print, progress=None):
    """Převede skladby do MP3 (MP3 soubory jen zkopíruje) do složky stage. Vrací velikost v bajtech."""
    from .audio_utils import load_audio, write_mp3
    from . import tags
    if os.path.isdir(stage):
        shutil.rmtree(stage)
    os.makedirs(stage, exist_ok=True)
    items = plan(tracks, folders)
    total = 0
    for i, (src, rel, d) in enumerate(items, 1):
        if progress:
            progress(i, len(items), os.path.basename(src))
        dst = os.path.join(stage, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if src.lower().endswith(".mp3"):
            shutil.copyfile(src, dst)
        else:
            write_mp3(dst, load_audio(src), kbps)
            tags.write(dst, d, cover=d.get("cover"))
        total += os.path.getsize(dst)
        log(tr("Připraveno: {name}", name=rel))
    return total


def burn(stage, letter, label="", speed="MAX", log=print):
    """Vypálí obsah složky stage jako datový disk (ISO 9660 + Joliet) a disk uzavře."""
    import comtypes
    import comtypes.client as cc
    try:
        comtypes.CoInitializeEx(comtypes.COINIT_MULTITHREADED)
    except Exception:
        pass
    from .drives import _recorder
    from .cdburn import BurnError
    rec = _recorder(letter)
    if rec is None:
        raise BurnError(tr("Mechanika nebyla nalezena."), tr("Vypalovací mechanika {d} nebyla nalezena.", d=letter))
    fmt = cc.CreateObject("IMAPI2.MsftDiscFormat2Data")
    fmt.Recorder = rec
    fmt.ClientName = "Re-Master"
    fmt.ForceMediaToBeClosed = True
    try:
        mtype = int(fmt.CurrentPhysicalMediaType)
    except Exception:
        mtype = 0
    if speed and speed != "MAX":
        try:
            x = int(speed.rstrip("x"))
            per_x = 75 if mtype in (1, 2, 3) else 676          # sektory za sekundu při 1× (CD / DVD)
            fmt.SetWriteSpeed(x * per_x, False)
        except Exception:
            pass
    fsi = cc.CreateObject("IMAPI2FS.MsftFileSystemImage")
    fsi.ChooseImageDefaults(rec)
    fsi.FileSystemsToCreate = 1 | 2                               # ISO 9660 + Joliet (dlouhé názvy, diakritika)
    fsi.VolumeName = (label or "Re-Master")[:16]
    log(tr("Sestavuji souborový systém disku…"))
    fsi.Root.AddTree(stage, False)
    image = fsi.CreateResultImage()
    log(tr("Vypaluji – průběh hlásí mechanika až na konci, vyčkejte prosím…"))
    from . import cdburn
    if cdburn.ABORT["cancel"]:
        raise BurnError(tr("Zápis přerušen"), tr("Zápis byl přerušen."))
    cdburn.ABORT["imapi"] = fmt
    try:
        fmt.Write(image.ImageStream)
    except Exception as e:
        if cdburn.ABORT["cancel"]:
            try:
                rec.ReleaseExclusiveAccess()
            except Exception:
                pass
            cdburn.release_drive(letter, log)
            raise BurnError(tr("Zápis přerušen"), tr("Zápis byl přerušen."))
        raise BurnError(tr("Vypalování se nezdařilo."), tr("Mechanika vrátila chybu: {e}", e=e))
    finally:
        cdburn.ABORT["imapi"] = None
    try:
        rec.EjectMedia()
    except Exception:
        pass
