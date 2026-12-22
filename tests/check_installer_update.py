# SPDX-License-Identifier: GPL-3.0-or-later
"""Zkouška skutečného instalátoru na Windows (běží jen v sestavení na GitHubu, mění nainstalované programy).

Nainstaluje Re-Master, spustí ho a pak ho zaktualizuje stejným příkazem jako program sám.
Ověří, že instalátor počká na zavření programu, přepíše soubory a program znovu spustí.
"""
import base64
import glob
import io
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time

import psutil
from PIL import Image, ImageGrab

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from core import updates  # noqa: E402

DIR = os.path.join(os.environ["ProgramFiles"], "Re-Master")
EXE = os.path.join(DIR, "ReMaster.exe")
SHOTS = ROOT / "update-shots"


def running():
    return [p for p in psutil.process_iter(["name"]) if (p.info["name"] or "").lower() == "remaster.exe"]


def until(cond, what, sec):
    end = time.time() + sec
    while not cond():
        if time.time() > end:
            shot("chyba")
            sys.exit("Nestalo se včas: " + what)
        time.sleep(0.2)
    print("ok:", what, flush=True)


def shot(name):
    SHOTS.mkdir(exist_ok=True)
    try:
        ImageGrab.grab().save(SHOTS / f"{name}.png")
    except OSError as e:
        print("Snímek obrazovky nejde:", e)


def shots_to_log():
    """Zmenšené snímky do výpisu sestavení (u ručně spuštěného), ať jdou zkontrolovat bez stahování."""
    for name in ("1-pred-aktualizaci", "2-prubeh-0", "2-prubeh-3", "3-po-aktualizaci"):
        f = SHOTS / f"{name}.png"
        if f.exists():
            buf = io.BytesIO()
            Image.open(f).convert("RGB").save(buf, "JPEG", quality=60)
            print(f"SNIMEK {name} " + base64.b64encode(buf.getvalue()).decode(), flush=True)


def main():
    setup = glob.glob(str(ROOT / "packaging" / "Output" / "ReMaster-Setup-*.exe"))[0]
    subprocess.run([setup, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"], check=True, timeout=240)
    subprocess.Popen([EXE], cwd=DIR)
    until(running, "program po instalaci běží", 30)
    time.sleep(8)
    shot("1-pred-aktualizaci")
    mark = os.path.join(DIR, "SOURCES.txt")
    good = open(mark, "rb").read()
    open(mark, "wb").write(b"stara verze")

    d = tempfile.mkdtemp()
    path = os.path.join(d, "ReMaster-Setup.exe")
    shutil.copy(setup, path)
    proc = updates.install(path, "cs")
    until(lambda: updates.install_started(path), "instalátor má oprávnění a čeká", 60)
    time.sleep(3)
    assert proc.poll() is None and open(mark, "rb").read() == b"stara verze", "instalátor nepočkal na zavření programu"
    old = {p.pid for p in running()}
    for p in running():
        p.kill()
    for i in range(8):
        time.sleep(1)
        shot(f"2-prubeh-{i}")
    until(lambda: proc.poll() is not None, "instalátor skončil", 240)
    assert proc.returncode == 0, proc.returncode
    assert open(mark, "rb").read() == good, "soubory se nepřepsaly"
    until(lambda: any(p.pid not in old for p in running()), "nová verze se sama spustila", 30)
    time.sleep(8)
    assert running(), "nová verze hned skončila"
    shot("3-po-aktualizaci")
    for p in running():
        p.kill()
    if os.environ.get("SHOTS_TO_LOG") == "true":
        shots_to_log()
    print("Aktualizace přes instalátor v pořádku.")


if __name__ == "__main__":
    main()
