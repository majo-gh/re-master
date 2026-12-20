# SPDX-License-Identifier: GPL-3.0-or-later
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


def _scsi(letter, cdb, data_len=0):
    """Pošle mechanice příkaz SCSI přímo (bez čekání na Windows). Vrací (scsi_status, sense, data),
    nebo None, když dotaz nejde poslat."""
    if sys.platform != "win32":
        return None
    import ctypes
    from ctypes import wintypes

    class SPTD(ctypes.Structure):
        _fields_ = [("Length", ctypes.c_ushort), ("ScsiStatus", ctypes.c_ubyte), ("PathId", ctypes.c_ubyte),
                    ("TargetId", ctypes.c_ubyte), ("Lun", ctypes.c_ubyte), ("CdbLength", ctypes.c_ubyte),
                    ("SenseInfoLength", ctypes.c_ubyte), ("DataIn", ctypes.c_ubyte),
                    ("DataTransferLength", ctypes.c_ulong), ("TimeOutValue", ctypes.c_ulong),
                    ("DataBuffer", ctypes.c_void_p), ("SenseInfoOffset", ctypes.c_ulong),
                    ("Cdb", ctypes.c_ubyte * 16)]

    class SPTDWB(ctypes.Structure):
        _fields_ = [("sptd", SPTD), ("filler", ctypes.c_ulong), ("sense", ctypes.c_ubyte * 32)]

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateFileW.restype = wintypes.HANDLE
    h = k32.CreateFileW(f"\\\\.\\{letter.rstrip(':')[:1]}:", 0xC0000000, 3, None, 3, 0, None)
    if h in (None, wintypes.HANDLE(-1).value):
        return None
    try:
        b = SPTDWB()
        buf = ctypes.create_string_buffer(max(1, data_len))
        b.sptd.Length = ctypes.sizeof(SPTD)
        b.sptd.CdbLength = len(cdb)
        for k, v in enumerate(cdb):
            b.sptd.Cdb[k] = v
        b.sptd.SenseInfoLength = 32
        b.sptd.DataIn = 1 if data_len else 2      # SCSI_IOCTL_DATA_IN / UNSPECIFIED
        b.sptd.DataTransferLength = data_len
        b.sptd.DataBuffer = ctypes.cast(buf, ctypes.c_void_p) if data_len else None
        b.sptd.TimeOutValue = 2                   # odpověď je okamžitá, i když se disk roztáčí
        b.sptd.SenseInfoOffset = SPTDWB.sense.offset
        ret = wintypes.DWORD()
        ok = k32.DeviceIoControl(h, 0x4D014, ctypes.byref(b), ctypes.sizeof(b), ctypes.byref(b), ctypes.sizeof(b),
                                 ctypes.byref(ret), None)       # IOCTL_SCSI_PASS_THROUGH_DIRECT
        if not ok:
            return None
        return b.sptd.ScsiStatus, bytes(b.sense), buf.raw[:data_len]
    finally:
        k32.CloseHandle(h)


def unit_ready(letter):
    """Dotaz SCSI TEST UNIT READY přímo na mechaniku. Vrací (ready, sense_key, asc, ascq),
    nebo None, když dotaz nejde poslat. Podle sense kódu se pozná, že se disk právě načítá
    (02/04/01) nebo že v mechanice žádný není (02/3A)."""
    r = _scsi(letter, [0, 0, 0, 0, 0, 0])
    if r is None:
        return None
    status, sense, _ = r
    if status == 0:
        return (True, 0, 0, 0)
    return (False, sense[2] & 0x0F, sense[12], sense[13])


def tray_open(letter):
    """Je mechanika otevřená? Dotaz GET EVENT STATUS NOTIFICATION (třída médium) – mechanika ho
    hlásí podle skutečné polohy šuplíku. True / False, None = nejde zjistit."""
    try:
        r = _scsi(letter, [0x4A, 0x01, 0, 0, 0x10, 0, 0, 0, 8, 0], 8)
    except Exception:
        return None
    if r is None or r[0] != 0 or len(r[2]) < 6:
        return None
    data = r[2]
    if data[2] & 0x07 != 4:                       # odpověď není pro třídu médium
        return None
    return bool(data[5] & 0x01)


def _loading(letter):
    """True, když mechanika hlásí, že se vložený disk právě načítá."""
    try:
        r = unit_ready(letter)
    except Exception:
        return False
    if not r or r[0]:
        return False
    _, key, asc, ascq = r
    return (key == 2 and asc == 0x04 and ascq in (0x00, 0x01, 0x07, 0x08)) or (key == 6 and asc == 0x28)


_tray = {}      # písmeno -> (čas, kdy byla mechanika naposledy vidět otevřená)


def _quick_state(letter):
    """Rychlý stav přímo z mechaniky (TEST UNIT READY), bez čekání na Windows.
    'open' = otevřená mechanika, 'loading' = disk se načítá (i chvíli po zavření mechaniky,
    než ho mechanika začne hlásit), 'none' = zavřená bez disku. None = disk je připravený
    nebo se mechaniky nejde zeptat – pak rozhodne IMAPI."""
    import time
    try:
        r = unit_ready(letter)
    except Exception:
        return None
    if not r or r[0]:
        return None
    _, key, asc, ascq = r
    if (key == 2 and asc == 0x04 and ascq in (0x00, 0x01, 0x07, 0x08)) or (key == 6 and asc == 0x28):
        return dict(state="loading", media="", seconds=0)
    if key == 2 and asc == 0x3A:                       # žádné médium
        if ascq == 0x02 and tray_open(letter) is not False:     # mechanika je otevřená
            _tray[letter] = time.monotonic()                     # (některé mechaniky hlásí „otevřená“
            return dict(state="open", media="", seconds=0)       # i chvíli po zavření – ověří se šuplík)
        if ascq == 0x02:
            _tray[letter] = time.monotonic()
            return dict(state="loading", media="", seconds=0)
        if time.monotonic() - _tray.get(letter, -99) < 8:
            return dict(state="loading", media="", seconds=0)   # právě zavřená – disk se teprve roztáčí
        return dict(state="none", media="", seconds=0)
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
    quick = _quick_state(letter)
    if quick is not None:                 # mechanika odpověděla hned – dotaz přes Windows (IMAPI) by se
        return quick                      # při roztáčení disku zasekl na mnoho sekund a nic by se neukázalo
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
            # IMAPI při roztáčení disku často hlásí jen „žádný disk“ – zeptáme se mechaniky přímo
            return dict(state="loading" if _loading(letter) else "none", media="", seconds=0)
        media = MEDIA_NAMES.get(mtype, "?")
        if mtype == 0:
            return dict(state="loading" if _loading(letter) else "none", media="", seconds=0)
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


def spin_down(letter):
    """Pošle mechanice pokyn k zastavení otáčení disku (SCSI START STOP UNIT, START=0, bez vysunutí).
    Disk zůstane v mechanice; při dalším čtení nebo zápisu se sám znovu roztočí.
    Některé mechaniky pokyn ignorují. Vrací True, když mechanika pokyn přijala."""
    try:
        r = _scsi(letter, [0x1B, 0x01, 0, 0, 0x00, 0])       # IMMED=1 – odpověď hned
    except Exception:
        return False
    return bool(r) and r[0] == 0


def parked(letter):
    """Kontrola mechaniky se zastaveným diskem, která disk znovu neroztočí (jen TEST UNIT READY).
    True = disk je pořád vložený (stojí nebo je připravený), False = něco se změnilo
    (otevřená mechanika, vyndaný disk…), None = nejde zjistit."""
    try:
        r = unit_ready(letter)
    except Exception:
        return None
    if r is None:
        return None
    ready, key, asc, ascq = r
    if ready:
        return True
    return key == 2 and asc == 0x04 and ascq == 0x02     # „mechanika potřebuje pokyn ke spuštění“ = disk stojí


def eject(letter):
    try:
        rec = _recorder(letter)
        if rec is not None:
            rec.EjectMedia()
    except Exception:
        pass
