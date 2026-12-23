# SPDX-License-Identifier: GPL-3.0-or-later
"""Zkouška přehrávače: předchozí / další skladba v seznamu a klávesy.

Spuštění: python tests/check_player.py
"""
import os
import pathlib
import sys
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
TMP = pathlib.Path(tempfile.mkdtemp(prefix="remaster-player-"))
os.environ["LOCALAPPDATA"] = str(TMP)
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import numpy as np  # noqa: E402
import soundfile as sf  # noqa: E402
from PySide6.QtCore import QSettings, Qt  # noqa: E402
from PySide6.QtMultimedia import QMediaPlayer  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

import app  # noqa: E402
from core import shortcuts  # noqa: E402

INI = str(TMP / "s.ini")


class Settings(QSettings):
    def __init__(self, *_):
        super().__init__(INI, QSettings.IniFormat)


app.QSettings = shortcuts.QSettings = Settings
s = Settings()
for k, v in {"ui/lang": "cs", "upd/days": 0, "ui/remember_files": "false"}.items():
    s.setValue(k, v)
s.sync()
qapp = QApplication(sys.argv)


def song(name):
    p = str(TMP / (name + ".flac"))
    sf.write(p, np.zeros((44100 * 8, 2)), 44100)
    return p


def main():
    a, b, c, b2 = (song(n) for n in ("1 Alfa", "2 Beta", "3 Gama", "2 Beta remaster"))
    w = app.Main(); w.show(); w.watcher.stop_evt.set()
    w.rm.add_paths([a, b, c])
    pl = app.PlayerDialog.open(a, w.rm)
    # stav přehrávání řídí zkouška: na zkušebním stroji nemusí být zvuková karta
    state = [QMediaPlayer.PlayingState]
    pl.player.playbackState = lambda: state[0]
    pl.player.mediaStatus = lambda: QMediaPlayer.LoadedMedia
    played = []
    pl.player.play = lambda: played.append(pl.path)
    here = lambda p: app.path_key(pl.path) == app.path_key(p)

    assert not pl.bprev.isEnabled() and pl.bnext.isEnabled()
    pl.bnext.click(); assert here(b) and played == [b], "při hraní se má pustit i další skladba"
    QTest.keyClick(pl, Qt.Key_Down); assert here(c) and played == [b, c]
    assert pl.bprev.isEnabled() and not pl.bnext.isEnabled()
    QTest.keyClick(pl, Qt.Key_Down); assert here(c), "na konci seznamu se nic neděje"
    state[0] = QMediaPlayer.PausedState; played.clear()
    QTest.keyClick(pl, Qt.Key_Up); assert here(b) and not played, "pozastavený přehrávač zůstane stát"

    # hlasitost; klávesy fungují i s vybraným posuvníkem
    v = pl.vol.value()
    QTest.keyClick(pl, Qt.Key_PageUp); assert pl.vol.value() == v + 5
    QTest.keyClick(pl.vol, Qt.Key_PageDown); assert pl.vol.value() == v and here(b)
    QTest.keyClick(pl.vol, Qt.Key_Up); assert here(a) and pl.vol.value() == v

    # smazaný soubor se přeskočí, odebraná skladba neudělá skok o dvě
    # (jen „jako“ smazaný – otevřený soubor by Windows smazat nedovolily)
    isfile = os.path.isfile
    os.path.isfile = lambda p: isfile(p) and app.path_key(p) != app.path_key(b)
    pl.step(1); assert here(c)
    os.path.isfile = isfile
    pl.step(-1); assert here(b)
    w.rm.forget([b]); pl.step(1); assert here(c)

    # posloucháním remasterované verze se jde na remasterovanou verzi sousední skladby
    w.rm.files.clear(); w.rm.add_paths([a, b, c]); a2 = song("1 Alfa remaster")
    for x, y in ((a, a2), (b, b2)):
        app.remember_pair(x, y, dict(lufs=-14.0, src_lufs=-18.0, lead_trim=0.0))
    app.PlayerDialog.open(a, w.rm); pl._switch(1); assert here(a2)
    pl.step(1); assert here(b2) and pl.brm.isChecked()
    pl.step(1); assert here(c)          # neremasterovaná skladba nemá co porovnávat
    pl.step(-1); assert here(b2), "volba Remasterovaná se pamatuje i přes skladbu, která ji nemá"
    app.PlayerDialog.open(a, w.rm); assert here(a2)
    pl._switch(0); pl.step(1); assert here(b), "stejně tak volba Původní"

    # vypnuté pamatování: otevření přehrávače začíná původní verzí, další skladby jdou podle přepínače
    pl._switch(1); s.setValue("player/version_keep", "false"); app.PlayerDialog.open(a, w.rm); assert here(a)
    pl._switch(1); pl.step(1); assert here(b2)

    # seznamy ostatních záložek
    w.tag.add_paths([a, c]); app.PlayerDialog.open(a, w.tag); pl.step(1); assert here(c)
    QTest.qWait(500)                    # průběh skladby se kreslí na pozadí
    pl.close(); w._quitting = True; w.close()
    print("Přehrávač: v pořádku")


main()
sys.stdout.flush()
