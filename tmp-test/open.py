"""Doba od spuštění instalátoru do zobrazení okna."""
import ctypes, glob, subprocess, sys, time
import ctypes.wintypes as W
import psutil
u = ctypes.windll.user32
CB = ctypes.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
def tree(p):
    try: return {p.pid, *(c.pid for c in p.children(recursive=True))}
    except psutil.Error: return set()
def windows(pids):
    out = []
    def f(h, _):
        pid = W.DWORD(); u.GetWindowThreadProcessId(h, ctypes.byref(pid))
        r = W.RECT(); u.GetWindowRect(h, ctypes.byref(r))
        if pid.value in pids and u.IsWindowVisible(h) and r.right - r.left > 50:
            b = ctypes.create_unicode_buffer(200); u.GetWindowTextW(h, b, 200); out.append(b.value)
        return True
    u.EnumWindows(CB(f), 0); return out
for exe in sorted(glob.glob("inst/**/*.exe", recursive=True)):
    for i in range(3):
        t = time.time(); p = subprocess.Popen([exe]); ps = psutil.Process(p.pid); child = None; seen = []
        while time.time() - t < 90:
            k = tree(ps)
            if child is None and len(k) > 1: child = time.time() - t
            w = [x for x in windows(k)]
            if w and (not seen or w != seen[-1][1]): seen.append((round(time.time() - t, 1), w))
            if any(u.FindWindowW("TWizardForm", None) for _ in [0]) and seen: break
            time.sleep(0.05)
        print("OTEVRENI", exe.split("\\")[-1], "podproces", round(child or -1, 1), "okna", seen, flush=True)
        for c in ps.children(recursive=True): c.kill()
        p.kill(); time.sleep(2)
