"""Vypalovací mechaniky a stav vloženého disku (Windows IMAPI2).

IMAPI2 je součástí Windows. Používá se jen ke zjištění názvu mechaniky,
stavu disku (prázdné CD-R, jiný disk, nic) a k vysunutí disku.
Samotné vypalování dělá cdrdao.
"""
import string
import sys

# typy médií IMAPI_MEDIA_PHYSICAL_TYPE
MEDIA_NAMES = {
    0: "?", 1: "CD-ROM", 2: "CD-R", 3: "CD-RW", 4: "DVD-ROM", 5: "DVD-RAM", 6: "DVD+R", 7: "DVD+RW",
    8: "DVD+R DL", 9: "DVD-R", 10: "DVD-RW", 11: "DVD-R DL", 12: "DVD-R DL", 13: "DVD+RW DL",
    14: "HD DVD-ROM", 15: "HD DVD-R", 16: "HD DVD-RAM", 17: "BD-ROM", 18: "BD-R", 19: "BD-RE",
}
CD_WRITABLE = (2, 3)
DATA_WRITABLE = (2, 3, 6, 7, 8, 9, 10, 11, 12, 13, 18, 19)   # CD-R/RW, DVD±R/RW (i DL), BD-R/RE


def _clean(s):
    return " ".join(str(s or "").split())


def _recorders():
    """[(písmeno 'F:', objekt rekordéru)] přes IMAPI2."""
    import comtypes.client as cc
    master = cc.CreateObject("IMAPI2.MsftDiscMaster2")
    out = []
    for i in range(master.Count):
        uid = master.Item(i)
        rec = cc.CreateObject("IMAPI2.MsftDiscRecorder2")
        rec.InitializeDiscRecorder(uid)
        paths = rec.VolumePathNames or ()
        letter = (paths[0][:2].upper() if paths else "")
        out.append((letter, rec))
    return out


def list_drives():
    """[{'letter': 'F:', 'label': 'F: PIONEER BD-RW BDR-UD03'}]"""
    if sys.platform != "win32":
        return []
    try:
        drives = []
        for letter, rec in _recorders():
            if not letter:
                continue
            name = _clean(f"{rec.VendorId} {rec.ProductId}")
            drives.append(dict(letter=letter, label=f"{letter} {name}".strip()))
        if drives:
            return sorted(drives, key=lambda d: d["letter"])
    except Exception:
        pass
    # záloha bez IMAPI2: jen písmena optických mechanik
    import ctypes
    k32 = ctypes.windll.kernel32
    return [dict(letter=f"{c}:", label=f"{c}: CD/DVD")
            for c in string.ascii_uppercase if k32.GetDriveTypeW(f"{c}:\\") == 5]


def _recorder(letter):
    for l, rec in _recorders():
        if l == letter.upper()[:2]:
            return rec
    return None


def media_status(letter, data=False):
    """Stav disku v mechanice.

    Vrací dict(state, media, seconds): state je 'none' (žádný disk), 'blank'
    (prázdné CD-R/CD-RW), 'notblank' (zapsané CD), 'unsupported' (DVD/BD…)
    'loading' (disk se právě načítá), 'upsidedown' (vložen obráceně)
    nebo 'unknown'. seconds = kapacita prázdného CD v sekundách.
    data=True: MP3 disk – vhodná jsou i DVD a BD; bytes = volné místo v bajtech, kind = CD/DVD/BD."""
    if sys.platform != "win32":
        return dict(state="unknown", media="", seconds=0)
    try:
        import comtypes.client as cc
        rec = _recorder(letter)
        if rec is None:
            return dict(state="unknown", media="", seconds=0)
        fmt = cc.CreateObject("IMAPI2.MsftDiscFormat2Data")
        fmt.Recorder = rec
        try:
            mtype = int(fmt.CurrentPhysicalMediaType)
        except Exception as e:
            hr = (getattr(e, "hresult", 0) or (e.args[0] if e.args and isinstance(e.args[0], int) else 0)) & 0xFFFFFFFF
            if hr in (0xC0AA0205, 0xC0AA0206, 0xC0AA0207):    # médium se načítá / mechanika je zaneprázdněná
                return dict(state="loading", media="", seconds=0)
            if hr == 0xC0AA0204:                                 # disk je vložen obráceně
                return dict(state="upsidedown", media="", seconds=0)
            return dict(state="none", media="", seconds=0)
        media = MEDIA_NAMES.get(mtype, "?")
        if mtype == 0:
            return dict(state="none", media="", seconds=0)
        kind = "BD" if media.startswith("BD") else "DVD" if media.startswith("DVD") else "CD"
        if mtype not in (DATA_WRITABLE if data else CD_WRITABLE):
            return dict(state="unsupported", media=media, seconds=0, kind=kind)
        try:
            blank = bool(fmt.MediaHeuristicallyBlank)
        except Exception:
            blank = False
        if not blank:
            return dict(state="notblank", media=media, seconds=0, kind=kind)
        try:
            sectors = int(fmt.TotalSectorsOnMedia)
        except Exception:
            sectors = 0
        return dict(state="blank", media=media, seconds=sectors / 75.0 if kind == "CD" else 0,
                    bytes=sectors * 2048, kind=kind)
    except Exception:
        return dict(state="unknown", media="", seconds=0)


def eject(letter):
    try:
        rec = _recorder(letter)
        if rec is not None:
            rec.EjectMedia()
    except Exception:
        pass
