# SPDX-License-Identifier: GPL-3.0-or-later
"""Příprava audio CD (WAV + CUE s CD-TEXTem a mezerami) a vypálení přes ImgBurn."""
import ctypes
import os
import string
import subprocess
import sys

import numpy as np

from .i18n import tr

from .audio_utils import load_audio, write_wav16, ascii_text

CD_MAX_SECONDS = 79 * 60 + 57
FRAME = 588  # vzorků na jeden CD sektor (1/75 s)


def msf(seconds):
    frames = int(round(seconds * 75))
    return f"{frames // 4500:02d}:{(frames // 75) % 60:02d}:{frames % 75:02d}"


def latin1_text(s):
    """Ponechá znaky z ISO-8859-1 (CD-TEXT), ostatní převede bez diakritiky."""
    out = []
    for ch in s or "":
        try:
            ch.encode("latin-1")
            out.append(ch)
        except UnicodeEncodeError:
            out.append(ascii_text(ch))
    return "".join(out).replace('"', "'")


def cue_escape(s, ascii_only):
    s = ascii_text(s) if ascii_only else latin1_text(s)
    return s[:80]


def total_seconds(tracks):
    """tracks: [{'duration', 'gap'}]; první skladba má vždy 2 s pregap."""
    t = 2.0
    for i, tk in enumerate(tracks):
        t += tk["duration"] + (tk.get("gap", 2.0) if i > 0 else 0.0)
    return t


def build_image(tracks, album, performer, out_dir, ascii_only=True, log=print, progress=None, cdtext=True):
    """Vytvoří trackNN.wav a disc.cue. Vrací cestu k CUE. cdtext=False: disk bez CD-TEXTu (starší přehrávače)."""
    os.makedirs(out_dir, exist_ok=True)
    lines = []
    if performer and cdtext:
        lines.append(f'PERFORMER "{cue_escape(performer, ascii_only)}"')
    if album and cdtext:
        lines.append(f'TITLE "{cue_escape(album, ascii_only)}"')
    for i, tk in enumerate(tracks, 1):
        if progress:
            progress(i, len(tracks), tk["title"])
        x = load_audio(tk["path"])
        pad = (-len(x)) % FRAME  # délka zarovnaná na celé sektory
        if pad:
            x = np.concatenate([x, np.zeros((pad, 2), np.float32)])
        wav = f"track{i:02d}.wav"
        write_wav16(os.path.join(out_dir, wav), x)
        lines.append(f'FILE "{wav}" WAVE')
        lines.append(f"  TRACK {i:02d} AUDIO")
        if cdtext:
            lines.append(f'    TITLE "{cue_escape(tk["title"], ascii_only)}"')
            lines.append(f'    PERFORMER "{cue_escape(tk.get("artist") or performer, ascii_only)}"')
        gap = float(tk.get("gap", 2.0))
        if i > 1 and gap > 0:
            lines.append(f"    PREGAP {msf(gap)}")
        lines.append("    INDEX 01 00:00:00")
    toc = ["CD_DA", ""]
    if cdtext:
        toc += ["CD_TEXT {", "  LANGUAGE_MAP { 0 : EN }", "  LANGUAGE 0 {",
                f'    TITLE "{cue_escape(album, ascii_only)}"',
                f'    PERFORMER "{cue_escape(performer, ascii_only)}"', "  }", "}", ""]
    for i, tr_ in enumerate(tracks, 1):
        toc += ["TRACK AUDIO"]
        if cdtext:
            toc += ["CD_TEXT {", "  LANGUAGE 0 {",
                    f'    TITLE "{cue_escape(tr_["title"], ascii_only)}"',
                    f'    PERFORMER "{cue_escape(tr_.get("artist") or performer, ascii_only)}"', "  }", "}"]
        gap = float(tr_.get("gap", 2.0))
        if i > 1 and gap > 0:
            fr = int(round(gap * 75))
            toc.append(f"PREGAP {fr // 4500}:{(fr // 75) % 60:02d}:{fr % 75:02d}")
        toc += [f'AUDIOFILE "track{i:02d}.wav" 0', ""]
    # CD-TEXT je v kódování ISO-8859-1: cdrdao bere řetězce z TOC bajt po bajtu, v UTF-8 by z „é“ byly dva znaky
    with open(os.path.join(out_dir, "disc.toc"), "w", encoding="latin-1", newline="\n") as f:
        f.write("\n".join(toc))
    cue = os.path.join(out_dir, "disc.cue")
    with open(cue, "w", encoding="latin-1", newline="\r\n") as f:
        f.write("\n".join(lines) + "\n")
    log(tr("Obraz CD připraven: {cue}", cue=cue))
    return cue


def find_imgburn():
    for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles")):
        if base:
            p = os.path.join(base, "ImgBurn", "ImgBurn.exe")
            if os.path.exists(p):
                return p
    return None


def optical_drives():
    if sys.platform != "win32":
        return []
    drives = []
    k32 = ctypes.windll.kernel32
    for letter in string.ascii_uppercase:
        if k32.GetDriveTypeW(f"{letter}:\\") == 5:  # DRIVE_CDROM
            drives.append(f"{letter}:")
    return drives


def burn(cue, drive, speed="16x", verify=False, imgburn=None, log=print):
    imgburn = imgburn or find_imgburn()
    if not imgburn:
        raise FileNotFoundError(tr("ImgBurn není nainstalovaný (https://www.imgburn.com)."))
    cmd = [imgburn, "/MODE", "WRITE", "/SRC", cue, "/DEST", drive,
           "/SPEED", speed, "/VERIFY", "YES" if verify else "NO",
           "/EJECT", "YES", "/WAITFORMEDIA", "/START", "/CLOSESUCCESS"]
    log(tr("Spouštím ImgBurn: {cmd}", cmd=" ".join(f'"{c}"' if " " in c else c for c in cmd)))
    if ABORT["cancel"]:
        raise BurnError(tr("Zápis přerušen"), tr("Zápis byl přerušen."))
    p = subprocess.Popen(cmd)
    ABORT["proc"] = p
    p.wait()
    ABORT["proc"] = None
    if ABORT["cancel"]:
        release_drive(drive, log)
        raise BurnError(tr("Zápis přerušen"), tr("Zápis byl přerušen."))
    r = p
    codes = {0: "Vypalování proběhlo bez chyb.", 1: "Vypalování nezačalo (mechanika není připravena?).",
             2: "Vypalování selhalo.", 3: "Kontrola (verify) selhala."}
    log(tr(codes[r.returncode]) if r.returncode in codes else tr("ImgBurn skončil s kódem {code}.", code=r.returncode))
    return r.returncode


# ------------------------------------------------------------------ cdrdao
def find_cdrdao():
    """cdrdao.exe přibalený k aplikaci (složka cdrdao vedle programu)."""
    bases = []
    if getattr(sys, "frozen", False):
        bases.append(os.path.dirname(sys.executable))
        bases.append(getattr(sys, "_MEIPASS", ""))
    bases.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    for b in bases:
        p = os.path.join(b, "cdrdao", "cdrdao.exe")
        if b and os.path.exists(p):
            return p
    return None


class BurnError(Exception):
    """Chyba vypalování se srozumitelným vysvětlením pro uživatele."""

    def __init__(self, title, message):
        super().__init__(message)
        self.title = title
        self.message = message


# (vzor ve výstupu cdrdao, klíč hlášení) – pořadí je důležité
_CDRDAO_ERRORS = [
    (("unit not ready", "no medium", "medium not present"), "nomedia"),
    (("not empty", "not appendable", "disk is not empty"), "notblank"),
    (("exceeds capacity", "too small", "not enough space", "capacity of"), "space"),
    (("not writable", "not recordable", "no cd-r", "cannot write"), "badmedia"),
    (("buffer under", "write data failed", "write error", "power calibration"), "write"),
    (("cannot open", "access denied", "permission denied", "cannot setup device"), "access"),
]


def explain_cdrdao(output, drive):
    low = output.lower()
    for patterns, key in _CDRDAO_ERRORS:
        if any(pt in low for pt in patterns):
            break
    else:
        key = "generic"
    d = drive.rstrip(":") + ":"
    texts = {
        "nomedia": (tr("Chybí disk."), tr("V mechanice {d} není disk.\nVložte prázdné médium CD-R a spusťte vypalování znovu.", d=d)),
        "notblank": (tr("Disk není prázdný."), tr("Disk v mechanice {d} už obsahuje data.\nVložte prázdné médium CD-R nebo smazané CD-RW.", d=d)),
        "space": (tr("Nedostatek místa na disku."), tr("Skladby se na vložený disk nevejdou. Použijte 80minutové médium, nebo odeberte některé skladby.")),
        "badmedia": (tr("Nevhodný disk"), tr("Do mechaniky {d} je vložený disk, na který nelze zapisovat. Použijte prázdné médium CD-R.", d=d)),
        "write": (tr("Zápis se nezdařil."), tr("Při zápisu došlo k chybě. Zkuste nižší rychlost vypalování (např. 8x) a nové médium. Tento disk už nejspíš nepůjde použít.")),
        "access": (tr("Mechanika není dostupná."), tr("Mechaniku {d} nelze otevřít.\nZavřete ostatní programy, které s mechanikou pracují (přehrávač, jiný vypalovací program), případně spusťte aplikaci Re-Master znovu jako správce.", d=d)),
        "generic": (tr("Vypalování se nezdařilo."), tr("Vypalování se nezdařilo. Podrobnosti najdete v protokolu pod tlačítky.")),
    }
    return BurnError(*texts[key])


# přerušení zápisu: běžící proces (cdrdao / ImgBurn) nebo zápis přes Windows (IMAPI2)
ABORT = {"cancel": False, "proc": None, "imapi": None}


def abort():
    """Přeruší právě probíhající zápis."""
    ABORT["cancel"] = True
    p = ABORT.get("proc")
    if p is not None and p.poll() is None:
        try:
            p.terminate()
        except Exception:
            pass
    fmt = ABORT.get("imapi")
    if fmt is not None:
        try:
            fmt.CancelWrite()
        except Exception:
            pass


IOCTL_STORAGE_MEDIA_REMOVAL = 0x2D4804
IOCTL_STORAGE_EJECT_MEDIA = 0x2D4808


def _win_unlock_eject(letter, eject=True):
    """Odemkne mechaniku (povolí vyjmutí disku) a vysune ji – přes Windows API."""
    if sys.platform != "win32":
        return False
    import ctypes
    from ctypes import wintypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateFileW.restype = wintypes.HANDLE
    h = k32.CreateFileW(f"\\\\.\\{letter}:", 0xC0000000, 3, None, 3, 0, None)
    if h in (None, wintypes.HANDLE(-1).value):
        return False
    try:
        ret = wintypes.DWORD()
        allow = ctypes.c_ubyte(0)        # PREVENT_MEDIA_REMOVAL.PreventMediaRemoval = FALSE
        k32.DeviceIoControl(h, IOCTL_STORAGE_MEDIA_REMOVAL, ctypes.byref(allow), 1, None, 0, ctypes.byref(ret), None)
        if eject:
            k32.DeviceIoControl(h, IOCTL_STORAGE_EJECT_MEDIA, None, 0, None, 0, ctypes.byref(ret), None)
        return True
    finally:
        k32.CloseHandle(h)


def release_drive(drive, log=print, eject=True):
    """Po přerušeném zápisu uvolní mechaniku – jinak by zůstala zamčená a nešla otevřít."""
    letter = drive.rstrip(":\\/")[:1]
    if not letter:
        return
    cdrdao = find_cdrdao()
    if cdrdao:
        try:
            flags = 0x08000000 if sys.platform == "win32" else 0
            subprocess.run([cdrdao, "unlock", "--device", letter, "--driver", "generic-mmc:0x10"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30, creationflags=flags)
        except Exception:
            pass
    try:
        _win_unlock_eject(letter, eject)
    except Exception:
        pass
    log(tr("Mechanika byla uvolněna."))


def _run_cdrdao(cmd, work_dir, log, progress=None, position=None):
    """position(sekundy): průběh čtení disku – řádky s časem „03:23:01“ se do protokolu nepíšou."""
    import re
    pos_rx = re.compile(r"^(\d{1,3}):(\d{2}):(\d{2})$")
    # čas v řádcích průběhu je od začátku aktuální stopy – připočítává se začátek stopy z „Analyzing track …: start mm:ss:ff“
    start_rx = re.compile(r"Analyzing track \d+.*?start (\d{1,3}):(\d{2}):(\d{2})")
    track_start, best = 0.0, 0.0
    flags = 0x08000000 if sys.platform == "win32" else 0  # CREATE_NO_WINDOW
    p = subprocess.Popen(cmd, cwd=work_dir, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         creationflags=flags)
    ABORT["proc"] = p
    buf, lines = b"", []
    rx = re.compile(r"Wrote (\d+) of (\d+) MB")
    while True:
        ch = p.stdout.read(1)
        if not ch:
            break
        if ch in (b"\r", b"\n"):
            line = buf.decode("utf-8", "replace").strip()
            buf = b""
            if not line:
                continue
            pm = pos_rx.match(line)
            if pm:                       # průběh čtení (mm:ss:ff) – jen do záhlaví, ne do protokolu
                if position:
                    mm, ss, ff = map(int, pm.groups())
                    best = max(best, track_start + mm * 60 + ss + ff / 75)   # průběh celého disku nikdy necouvá
                    position(best)
                continue
            sm = start_rx.search(line)
            if sm:
                mm, ss, ff = map(int, sm.groups())
                track_start = mm * 60 + ss + ff / 75
            m = rx.search(line)
            if m:
                if progress:
                    progress(int(m.group(1)) / max(1, int(m.group(2))), line)
            else:
                lines.append(line)
                log(line)
        else:
            buf += ch
    return p.wait(), "\n".join(lines)


def burn_cdrdao(work_dir, drive, speed="16x", simulate=False, verify=False, log=print,
                progress=None, cdrdao=None, verify_progress=None):
    """Vypálí disc.toc z pracovní složky programem cdrdao (Disc-At-Once, CD-TEXT).

    Při chybě vyvolá BurnError se srozumitelným vysvětlením."""
    cdrdao = cdrdao or find_cdrdao()
    if not cdrdao:
        raise BurnError(tr("Vypalování se nezdařilo."), tr("Vestavěný modul (CDRDAO) nebyl nalezen."))
    dev = drive.rstrip(":")
    cmd = [cdrdao, "simulate" if simulate else "write", "--device", dev,
           "--driver", "generic-mmc:0x10", "-n"]
    if not (verify and not simulate):
        cmd.append("--eject")
    if speed and speed.upper() != "MAX":
        cmd += ["--speed", speed.lower().rstrip("x")]
    cmd.append("disc.toc")
    log(tr("Spouštím vestavěný modul (CDRDAO): {cmd}", cmd=" ".join(cmd[1:])))
    if ABORT["cancel"]:
        raise BurnError(tr("Zápis přerušen"), tr("Zápis byl přerušen."))
    rc, out = _run_cdrdao(cmd, work_dir, log, progress)
    ABORT["proc"] = None
    if ABORT["cancel"]:
        release_drive(drive, log)
        raise BurnError(tr("Zápis přerušen"), tr("Zápis byl přerušen."))
    if rc != 0:
        raise explain_cdrdao(out, drive)
    if verify and not simulate:
        verify_disc(cdrdao, work_dir, drive, log, verify_progress)
    log(tr("Zkušební zápis proběhl bez chyb.") if simulate else tr("Vypalování proběhlo bez chyb."))
    return 0


def _toc_tracks(text):
    """Délky stop v rámcích (1/75 s) a názvy z TOC souboru cdrdao."""
    import re
    tracks, cur = [], None
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("TRACK AUDIO"):
            cur = dict(frames=0, title="")
            tracks.append(cur)
        elif cur is not None:
            m = re.match(r'(?:AUDIO)?FILE\s+"[^"]*"\s+\S+\s+(\d+):(\d+):(\d+)', line)
            if m:
                mm, ss, ff = map(int, m.groups())
                cur["frames"] += (mm * 60 + ss) * 75 + ff
            m = re.match(r'TITLE\s+"(.*)"', line)
            if m and not cur["title"]:
                cur["title"] = m.group(1)
    return tracks


def verify_disc(cdrdao, work_dir, drive, log, progress=None):
    """Kontrola po vypálení: načte z disku obsah (TOC) a CD-TEXT a porovná je s tím, co se mělo zapsat.
    progress(podíl 0–1): průběh čtení disku pro záhlaví."""
    import os
    log(tr("Kontroluji vypálený disk…"))
    if progress:
        progress(0.0)
    out_toc = os.path.join(work_dir, "verify.toc")
    if os.path.exists(out_toc):
        os.remove(out_toc)
    # délka disku ze připravených stop (WAV 44,1 kHz, 16 bit, stereo) – pro průběh čtení
    total = 2.0
    for f in os.listdir(work_dir):
        if f.startswith("track") and f.endswith(".wav"):
            total += max(0, os.path.getsize(os.path.join(work_dir, f)) - 44) / (44100 * 4) + 2.0
    pos = (lambda sec: progress(min(1.0, sec / total))) if progress else None
    rc, out = _run_cdrdao([cdrdao, "read-toc", "--device", drive.rstrip(":"), "verify.toc"], work_dir, log, position=pos)
    from .drives import eject
    eject(drive)
    if rc != 0 or not os.path.exists(out_toc):
        raise BurnError(tr("Kontrola se nezdařila."), tr("Vypálený disk se nepodařilo přečíst. Zkuste ho přehrát v přehrávači."))
    with open(os.path.join(work_dir, "disc.toc"), encoding="latin-1") as f:
        want = f.read()
    with open(out_toc, encoding="latin-1", errors="replace") as f:
        got = f.read()
    wn = len([l for l in want.splitlines() if l.strip().startswith("TRACK AUDIO")])
    gt = _toc_tracks(got)
    if len(gt) != wn:
        raise BurnError(tr("Kontrola se nezdařila."), tr("Na disku je {got} stop místo {want}.", got=len(gt), want=wn))
    has_text = "CD_TEXT" in got
    log(tr("Kontrola v pořádku: {n} stop{cdtext}.", n=wn, cdtext=tr(", CD-TEXT přečten") if has_text else ""))
