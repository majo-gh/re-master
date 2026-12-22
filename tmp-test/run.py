"""Celá aktualizace nainstalované zkušební verze: klávesou Enter potvrdí dotaz a čeká na novou verzi."""
import base64, ctypes, io, os, re, subprocess, sys, time
import psutil
from PIL import ImageGrab
u = ctypes.windll.user32
EXE = os.path.join(os.environ["ProgramFiles"], "Re-Master", "ReMaster.exe")
def shot(n):
    b = io.BytesIO(); ImageGrab.grab().convert("RGB").save(b, "JPEG", quality=55)
    print("SNIMEK", n, base64.b64encode(b.getvalue()).decode(), flush=True)
def until(c, what, sec):
    end = time.time() + sec
    while not c():
        if time.time() > end:
            shot("chyba"); sys.exit("Nestalo se: " + what)
        time.sleep(0.3)
    print("ok:", what, flush=True)
win = lambda t: (lambda h: h if h and u.IsWindowVisible(h) else 0)(u.FindWindowW(None, t))
start = time.time()
subprocess.Popen([EXE])
until(lambda: win("Aktualizace"), "dotaz na novou verzi", 60)
time.sleep(1); shot("a-dotaz")
u.PostMessageW(win("Aktualizace"), 0x100, 0x0D, 0); u.PostMessageW(win("Aktualizace"), 0x101, 0x0D, 0)
time.sleep(4); shot("b-stahovani")
until(lambda: win("Aktualizace Re-Master audio"), "okno instalace", 120)
time.sleep(3); shot("c-instalace")
until(lambda: not win("Aktualizace Re-Master audio"), "instalace skončila", 180)
until(lambda: win("Aktualizace"), "potvrzení nové verze", 60)
time.sleep(1); shot("d-hotovo")
print("ok: celá aktualizace")
