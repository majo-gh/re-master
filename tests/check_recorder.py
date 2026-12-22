# SPDX-License-Identifier: GPL-3.0-or-later
"""Zkouška záznamu s náhradním zdrojem zvuku (bez Spotify a bez zvukové karty).

  * zvuk nepřichází z prvního procesu -> záznam přejde na správný a další skladby uloží,
  * zvuk nepřichází vůbec -> uživatel dostane upozornění a nic se neuloží,
  * aplikace hraje na jiném zařízení -> upozornění, neúplná skladba se neuloží,
  * dlouhé ticho uprostřed skladby -> zdroj zvuku se nemění,
  * zastavení ještě během spouštění.
Scénáře běží souběžně v reálném čase (asi 40 s). Spuštění: python tests/check_recorder.py
"""
import os
import pathlib
import sys
import tempfile
import threading
import time

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
TMP = tempfile.mkdtemp(prefix="remaster-rec-")

from core import crashlog, process_loopback, winproc  # noqa: E402
from core.i18n import WARN  # noqa: E402
from core.recorder import Recorder  # noqa: E402

crashlog._dir = os.path.join(TMP, "logs")
os.makedirs(crashlog._dir)
SCENE = {}          # aplikace -> popis scénáře


class FakeCapture:
    """Posílá zvuk po 10 ms jako Windows; tón jen z procesů, které ve scénáři hrají."""

    def __init__(self, pid, on_data, log=print):
        self.scene = next(s for s in SCENE.values() if pid in s["roots"])
        self.pid, self.on_data, self.stopped = pid, on_data, threading.Event()

    def start(self, timeout=10):
        self.scene["opened"].append(self.pid)
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        t = np.arange(441) / 44100
        tone = np.repeat((0.3 * np.sin(2 * np.pi * 500 * t)).astype(np.float32)[:, None], 2, axis=1)
        due = time.monotonic()
        while not self.stopped.is_set():
            at = time.monotonic() - self.scene["t0"]
            on = self.pid in self.scene["sound"] and not any(a <= at < b for a, b in self.scene["quiet"])
            self.on_data(tone if on else tone * 0)
            due += 0.01
            time.sleep(max(0, due - time.monotonic()))

    def stop(self):
        self.stopped.set()


def find_app(exe):
    s = SCENE[exe]
    playing = s["playing"](time.monotonic() - s["t0"]) if callable(s["playing"]) else s["playing"]
    return s["roots"], playing, "zkouška"


def run(name, roots, playing, sound, titles, length, quiet=()):
    out, log = os.path.join(TMP, name), []
    s = SCENE[name] = dict(roots=roots, playing=playing, sound=sound, quiet=quiet, opened=[], t0=time.monotonic())
    rec = Recorder(out, source="app", app=name, min_length=2, log=log.append)
    rec._now = lambda: next((t for a, t in reversed(titles) if time.monotonic() - s["t0"] >= a), None)
    rec.start()
    time.sleep(length)
    rec.stop()
    return sorted(os.listdir(out)), log, s["opened"]


def wrong_process():
    files, log, opened = run("a.exe", [1, 2], [2], {2}, [(0, None), (0.5, ("X", "A")), (8, ("X", "B")), (16, ("X", "C"))], 22)
    assert opened == [1, 2], opened
    assert files == ["01. B - X.flac"], (files, log)       # A je bez začátku, C se přerušila zastavením


def no_sound():
    files, log, opened = run("b.exe", [3, 4], [3], set(), [(0, ("X", "A")), (18, ("X", "B"))], 24)
    assert files == [], files
    assert opened == [3, 4, 4], opened
    assert sum(m.startswith(WARN) for m in log) >= 1, log


def other_device():
    # aplikace hraje jinde, v 9. sekundě se přepne na tento počítač: A je bez začátku, B už celá
    files, log, opened = run("e.exe", [7, 8], [], {7}, [(0, ("X", "A")), (12, ("X", "B")), (19, ("X", "C"))], 23, quiet=((0, 9),))
    assert opened == [7], opened
    assert sum(m.startswith(WARN) for m in log) == 1, log
    assert files == ["01. B - X.flac"], (files, log)


def moved_away():
    # B hraje na tomto počítači jen začátkem, pak jinde; na počítač se vrátí až uprostřed D
    files, log, opened = run("f.exe", [9], lambda t: [] if 11 <= t < 27 else [9], {9},
                             [(0, None), (0.5, ("X", "A")), (7, ("X", "B")), (18, ("X", "C")), (23, ("X", "D")), (32, ("X", "E"))],
                             37, quiet=((11, 27),))
    assert opened == [9], opened
    assert sum("nepřichází" in m for m in log) == 1, log
    assert files == ["01. A - X.flac"], (files, log)


def quiet_part():
    files, log, opened = run("c.exe", [5, 6], [5], {5}, [(0, None), (0.5, ("X", "A")), (15, ("X", "B"))], 20, quiet=((3, 12),))
    assert opened == [5], opened
    assert files == ["01. A - X.flac"], (files, log)


def stopped_early():
    rec = Recorder(os.path.join(TMP, "d"), source="app", app="d.exe", log=lambda t: None)
    rec.stop(); rec.start()
    assert not rec.threads


def main():
    process_loopback.ProcessLoopbackCapture = FakeCapture
    process_loopback.supported = lambda: True
    winproc.find_app = find_app
    failed = []

    def job(fn):
        try:
            fn(); print(f"  ok   {fn.__name__}")
        except Exception as e:  # noqa: BLE001
            failed.append(fn.__name__); print(f"  FAIL {fn.__name__}: {type(e).__name__} {e}")
    ts = [threading.Thread(target=job, args=(f,)) for f in (wrong_process, no_sound, other_device, moved_away, quiet_part, stopped_early)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    if failed:
        sys.exit("Záznam nefunguje správně: " + ", ".join(failed))


if __name__ == "__main__":
    main()
