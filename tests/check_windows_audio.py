# SPDX-License-Identifier: GPL-3.0-or-later
"""Zkouška dotazů na procesy a zvuk ve Windows (jen Windows).

Když je v počítači zvukový výstup, přehraje v jiném procesu tón a nahraje ho přes záznam jedné aplikace.
S volbou --need-sound je chybějící zvukový výstup chyba. Spuštění: python tests/check_windows_audio.py
"""
import os
import pathlib
import struct
import subprocess
import sys
import tempfile
import threading
import time
import wave
from math import pi, sin

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def in_thread(fn):
    """Dotazy na zvuk běží v programu vždy v pracovním vlákně."""
    out = []

    def job():
        try:
            out.append((fn(), None))
        except Exception as e:  # noqa: BLE001
            out.append((None, e))
    t = threading.Thread(target=job)
    t.start(); t.join()
    if out[0][1]:
        raise out[0][1]
    return out[0][0]


def main():
    if sys.platform != "win32":
        print("Jen pro Windows – přeskočeno."); return
    from core import media_session, process_loopback, winproc
    t = time.perf_counter()
    procs = winproc.processes()
    ms = (time.perf_counter() - t) * 1000
    assert os.getpid() in procs and procs[os.getpid()][0] == os.getppid(), "seznam procesů"
    assert os.path.normcase(winproc.exe_path(os.getpid())) == os.path.normcase(sys._base_executable) \
        or winproc.exe_path(os.getpid()).lower().endswith("python.exe"), winproc.exe_path(os.getpid())
    print(f"  ok   {len(procs)} procesů za {ms:.0f} ms")
    print("  ok   relace přehrávání:", in_thread(media_session.sessions))

    tone = os.path.join(tempfile.mkdtemp(), "ton.wav")
    with wave.open(tone, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(44100)
        w.writeframes(b"".join(struct.pack("<h", int(12000 * sin(2 * pi * 500 * i / 44100))) for i in range(44100 * 12)))
    child = subprocess.Popen([sys.executable, "-c", f"import winsound; winsound.PlaySound({tone!r}, winsound.SND_FILENAME)"])
    try:
        time.sleep(3)
        sessions = in_thread(winproc.audio_sessions)
        print("  ok   zvukové relace:", sessions)
        name = os.path.basename(winproc.exe_path(child.pid)).lower()
        print("  ok   nalezeno:", in_thread(lambda: winproc.find_app(name)))
        if not any(active for _, active, _ in sessions):
            if "--need-sound" in sys.argv:
                sys.exit("Zvuk se nepřehrává.")
            print("Bez zvukového výstupu – záznam se nezkouší."); return
        pid = next(p for p, active, _ in sessions if active and p != 0)
        assert in_thread(lambda: winproc.find_app(name))[1], "hrající proces nenalezen"
        for target, expect in ((pid, True), (os.getppid(), None)):
            data = []
            cap = process_loopback.ProcessLoopbackCapture(target, data.append)
            cap.start(); time.sleep(2); cap.stop()
            peak = max((float(abs(x).max()) for x in data), default=0.0)
            print(f"  proces {target}: bloků {len(data)}, špička {peak:.3f}")
            assert expect is None or (peak > 0.01) == expect, "záznam jedné aplikace je tichý"
    finally:
        child.kill()


if __name__ == "__main__":
    main()
