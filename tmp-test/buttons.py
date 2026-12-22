import base64, ctypes, glob, io, os, subprocess, time
import ctypes.wintypes as W
from PIL import Image, ImageGrab
u = ctypes.windll.user32
CB = ctypes.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
def text(h):
    b = ctypes.create_unicode_buffer(200); u.GetWindowTextW(h, b, 200); return b.value
def button(root, t):
    out = []
    def f(h, _):
        if u.IsWindowVisible(h) and text(h).replace("&", "").startswith(t): out.append(h)
        return True
    u.EnumChildWindows(root, CB(f), 0)
    if not out:
        al = []
        def g(h, _): al.append((text(h), bool(u.IsWindowVisible(h)))); return True
        u.EnumChildWindows(root, CB(g), 0); print("OKNA", t, text(root), al); shot("chyba", root)
    return out[0]
def shot(n, h):
    u.SetForegroundWindow(h); time.sleep(0.7); r = W.RECT(); u.GetWindowRect(h, ctypes.byref(r))
    b = io.BytesIO(); ImageGrab.grab((r.left, r.top, r.right, r.bottom)).convert("RGB").save(b, "JPEG", quality=70)
    print("SNIMEK", n, base64.b64encode(b.getvalue()).decode(), flush=True)
exe = glob.glob("packaging/Output/*.exe")[0]
app = subprocess.Popen([os.path.join(os.environ["ProgramFiles"], "Re-Master", "ReMaster.exe")]); time.sleep(8)
for lang, cancel, nxt, un in (("czech", "Storno", "Dal", "Odinst"), ("english", "Cancel", "Next", "Uninstall the")):
    p = subprocess.Popen([exe, "/LANG=" + lang]); time.sleep(5)
    h = 0
    while not h: h = u.FindWindowW("TWizardForm", None); time.sleep(0.5)
    u.PostMessageW(button(h, nxt), 0xF5, 0, 0); time.sleep(3)      # běžící program: Další ukáže upozornění
    u.PostMessageW(button(h, cancel), 0xF5, 0, 0); time.sleep(1); shot(lang + "-1", h)
    app.kill(); time.sleep(2)
    u.PostMessageW(button(h, nxt), 0xF5, 0, 0); time.sleep(4)      # krok Nainstalovaná verze
    def f(c, _):
        k = ctypes.create_unicode_buffer(99); u.GetClassNameW(c, k, 99)
        if "CheckListBox" in k.value and u.IsWindowVisible(c):
            for m in (0x100, 0x101): u.PostMessageW(c, m, 0x28, 0)
            for m in (0x100, 0x101): u.PostMessageW(c, m, 0x20, 0)
        return True
    u.EnumChildWindows(h, CB(f), 0); time.sleep(1)
    u.PostMessageW(button(h, cancel), 0xF5, 0, 0); time.sleep(1); shot(lang + "-2", h)
    subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)]); time.sleep(1)
    app = subprocess.Popen([os.path.join(os.environ["ProgramFiles"], "Re-Master", "ReMaster.exe")]); time.sleep(8)
