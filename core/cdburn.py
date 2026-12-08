"""Příprava audio CD (WAV + CUE s CD-TEXTem a mezerami) a vypálení přes ImgBurn."""
import ctypes
import os
import string
import subprocess
import sys

import numpy as np

from .i18n import tr

from .audio_utils import SR, load_audio, write_wav16, ascii_text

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


def build_image(tracks, album, performer, out_dir, ascii_only=True, log=print, progress=None):
    """Vytvoří trackNN.wav a disc.cue. Vrací cestu k CUE."""
    os.makedirs(out_dir, exist_ok=True)
    lines = []
    if performer:
        lines.append(f'PERFORMER "{cue_escape(performer, ascii_only)}"')
    if album:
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
        lines.append(f'    TITLE "{cue_escape(tk["title"], ascii_only)}"')
        lines.append(f'    PERFORMER "{cue_escape(tk.get("artist") or performer, ascii_only)}"')
        gap = float(tk.get("gap", 2.0))
        if i > 1 and gap > 0:
            lines.append(f"    PREGAP {msf(gap)}")
        lines.append("    INDEX 01 00:00:00")
    toc = ["CD_DA", "", "CD_TEXT {", "  LANGUAGE_MAP { 0 : EN }", "  LANGUAGE 0 {",
           f'    TITLE "{cue_escape(album, ascii_only)}"',
           f'    PERFORMER "{cue_escape(performer, ascii_only)}"', "  }", "}", ""]
    for i, tr_ in enumerate(tracks, 1):
        toc += ["TRACK AUDIO", "CD_TEXT {", "  LANGUAGE 0 {",
                f'    TITLE "{cue_escape(tr_["title"], ascii_only)}"',
                f'    PERFORMER "{cue_escape(tr_.get("artist") or performer, ascii_only)}"', "  }", "}"]
        gap = float(tr_.get("gap", 2.0))
        if i > 1 and gap > 0:
            fr = int(round(gap * 75))
            toc.append(f"PREGAP {fr // 4500}:{(fr // 75) % 60:02d}:{fr % 75:02d}")
        toc += [f'AUDIOFILE "track{i:02d}.wav" 0', ""]
    with open(os.path.join(out_dir, "disc.toc"), "w", encoding="utf-8", newline="\n") as f:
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
    r = subprocess.run(cmd)
    codes = {0: "Vypáleno bez chyb.", 1: "Vypalování nezačalo (mechanika není připravena?).",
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


def burn_cdrdao(work_dir, drive, speed="16x", simulate=False, log=print, progress=None, cdrdao=None):
    """Vypálí disc.toc z pracovní složky programem cdrdao (Disc-At-Once, CD-TEXT)."""
    import re
    cdrdao = cdrdao or find_cdrdao()
    if not cdrdao:
        raise FileNotFoundError(tr("Vestavěný vypalovací modul cdrdao nebyl nalezen."))
    cmd = [cdrdao, "simulate" if simulate else "write", "--device", drive.rstrip(":"),
           "--driver", "generic-mmc:0x10", "-n", "--eject"]
    if speed and speed.upper() != "MAX":
        cmd += ["--speed", speed.lower().rstrip("x")]
    cmd.append("disc.toc")
    log(tr("Spouštím cdrdao: {cmd}", cmd=" ".join(cmd[1:])))
    flags = 0x08000000 if sys.platform == "win32" else 0  # CREATE_NO_WINDOW
    p = subprocess.Popen(cmd, cwd=work_dir, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         creationflags=flags)
    buf = b""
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
            m = rx.search(line)
            if m and progress:
                done, total = int(m.group(1)), max(1, int(m.group(2)))
                progress(done / total, line)
            elif not m:
                log(line)
        else:
            buf += ch
    rc = p.wait()
    log(tr("Vypáleno bez chyb.") if rc == 0 else tr("cdrdao skončil s chybou (kód {code}).", code=rc))
    return rc
