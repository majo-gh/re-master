# SPDX-License-Identifier: GPL-3.0-or-later
"""Zkouška: remasterovaná skladba jde vrátit do původní podoby přímo v seznamu Remasteringu.

Spuštění: python tests/check_revert.py
"""
import os
import pathlib
import sys
import tempfile
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
TMP = pathlib.Path(tempfile.mkdtemp(prefix="remaster-revert-"))
os.environ["LOCALAPPDATA"] = str(TMP)
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import numpy as np  # noqa: E402
import soundfile as sf  # noqa: E402
from PySide6.QtCore import QFile, QSettings  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

import app  # noqa: E402
from core import backup  # noqa: E402

INI = str(TMP / "s.ini")


class Settings(QSettings):
    def __init__(self, *_):
        super().__init__(INI, QSettings.IniFormat)


app.QSettings = Settings
s = Settings()
for k, v in {"ui/lang": "cs", "upd/days": 0, "ui/remember_files": "true", "rm/backup": "true",
             "rm/backup_dir": str(TMP / "zalohy")}.items():
    s.setValue(k, v)
s.sync()
QMessageBox.exec = lambda self: QMessageBox.Yes
QMessageBox.warning = staticmethod(lambda *a, **k: warned.append(a[-1]))
# Koš na zkušebním stroji nemusí být – soubor se jen odsune stranou
QFile.moveToTrash = staticmethod(lambda p, *a: (os.replace(p, p + ".kos"), True)[1])
warned = []
qapp = QApplication(sys.argv)


def wait(cond, sec=60):
    t = time.monotonic()
    while not cond():
        qapp.processEvents(); time.sleep(0.01)
        if time.monotonic() - t > sec:
            raise SystemExit("CHYBA: vypršel čas")


def song(name, freq, ext=".flac"):
    p = TMP / "hudba" / (name + ext)
    p.parent.mkdir(exist_ok=True)
    t = np.arange(44100 * 4) / 44100
    x = 0.08 * np.sin(2 * np.pi * freq * t) * (1 + 0.3 * np.sin(2 * np.pi * 2 * t))
    sf.write(p, np.column_stack([x, x]), 44100)
    if ext == ".flac":
        from mutagen.flac import FLAC
        f = FLAC(p); f["title"] = name; f["artist"] = "Zkouška"; f.save()
    return str(p)


def pcm(p):
    return sf.read(p, dtype="int16")[0]


def row(rm, p):
    for i in range(rm.files.count()):
        if app.path_key(rm.files.item(i).text()) == app.path_key(p):
            return i
    raise SystemExit(f"CHYBA: {p} v seznamu není")


def level(rm, p):
    return rm.files.item(row(rm, p), 2).text()


def remaster(w, paths, fmt):
    rm = w.rm
    rm.out.setText(str(TMP / "vystup")); rm.match.setChecked(False)
    rm.bits.setCurrentIndex(("flac", "flac24", "mp3", "flac+mp3").index(fmt))
    rm.add_paths(paths)
    wait(lambda: all(level(rm, p) not in ("", "…") for p in paths))
    before = {p: level(rm, p) for p in paths}
    rm.files.selectAll(); rm.run()
    wait(lambda: w.banner.busy["rm"]); wait(lambda: not w.banner.busy["rm"], 120)
    for p in paths:
        assert rm.files.item(row(rm, p)).data(app.MARK) == "done", p
        assert level(rm, p) != before[p], "hodnoty po remasteringu se nezměnily"
    return before


def again(w, p):
    """Znovu remasteruje skladbu, která už v seznamu je."""
    w.rm.files.clearSelection(); w.rm.files.selectRow(row(w.rm, p))
    w.rm.run(True); wait(lambda: w.banner.busy["rm"]); wait(lambda: not w.banner.busy["rm"], 120)


def check(w, p, before):
    """Po vrácení: bez fajfky, původní hodnoty, volba už není dostupná."""
    rm = w.rm
    wait(lambda: level(rm, p) not in ("", "…"))
    assert level(rm, p) == before[p], (level(rm, p), before[p])
    assert rm.files.item(row(rm, p)).data(app.MARK) is None
    assert not rm._remastered_files(p), "volba má být po vrácení nedostupná"
    assert not backup.history_of(rm.s, p)


def main():
    out = TMP / "vystup"
    w = app.Main(); w.show(); w.watcher.stop_evt.set()
    # FLAC -> FLAC, i když je mezitím soubor přejmenovaný (záložka Tagy)
    a, b, c = song("Alfa", 440), song("Beta", 550), song("Gama", 660)
    raw = {p: open(p, "rb").read() for p in (a, b, c)}
    before = remaster(w, [a, b, c], "flac")
    fa, fb, fc = (next(f for f in out.glob("*.flac") if n in f.name) for n in ("Alfa", "Beta", "Gama"))
    assert not np.array_equal(pcm(fa)[:1000], pcm(a)[:1000])
    assert len(w.tag.paths()) == 3, w.tag.paths()
    w.rm.revert([a]); check(w, a, before)
    assert np.array_equal(pcm(fa), pcm(a)) and backup.read_mark(str(fa)) is None
    assert w.rm._remastered_files(b), "ostatní skladby musí jít vrátit dál"
    # porovnání po novém spuštění (dvojice se najde v historii) a po přejmenování v Tagách
    app.COMPARE.clear()
    for p, f in ((b, fb), (str(fb), fb)):
        pair = app.pair_of(p)
        assert pair and app.path_key(pair["src"]) == app.path_key(b) and app.path_key(pair["dst"]) == app.path_key(str(f))
        assert pair["gain"] > 1; app.COMPARE.clear()
    assert app.pair_of(a) is None
    os.replace(fc, out / "Gama2.flac"); app.pairs_renamed({str(fc): str(out / "Gama2.flac")}); fc = out / "Gama2.flac"
    assert app.pair_of(c)["dst"] == str(fc)
    os.replace(fb, out / "Jiné jméno.flac")
    w.rm.revert([b]); check(w, b, before)
    assert np.array_equal(pcm(out / "Jiné jméno.flac"), pcm(b))

    # po zavření a novém spuštění
    w.save_state(); app.COMPARE.clear(); w._quitting = True; w.close()
    w = app.Main(); w.show(); w.watcher.stop_evt.set(); w.restore_files() if not w.rm.files.count() else None
    assert w.rm.files.item(row(w.rm, c)).data(app.MARK) == "done"
    w.rm.revert([c]); check(w, c, before)
    assert np.array_equal(pcm(fc), pcm(c))

    # FLAC + MP3: jedna původní skladba, MP3 pryč
    d = song("Delta", 330); raw[d] = open(d, "rb").read()
    before = remaster(w, [d], "flac+mp3")
    assert len([f for f in out.glob("*Delta*")]) == 2
    w.rm.revert([d]); check(w, d, before)
    assert [f.suffix for f in out.glob("*Delta*") if f.suffix != ".kos"] == [".flac"]
    assert not any(p.lower().endswith(".mp3") for p in w.tag.paths())

    # záloha přidaná do seznamu: přehrávač k ní najde remasterovanou verzi; chybí-li původní soubor, hraje záloha
    k = song("Kilo", 610); remaster(w, [k], "flac"); fk = next(out.glob("*Kilo*"))
    zk = next((TMP / "zalohy").glob("*/Kilo.flac")); app.COMPARE.clear()
    pair = app.pair_of(str(zk))
    assert pair and pair["src"] == str(zk) and app.path_key(pair["dst"]) == app.path_key(str(fk))
    app.COMPARE.clear(); os.replace(k, k + ".pryc")
    assert app.path_key(app.pair_of(str(fk))["src"]) == app.path_key(str(zk))
    os.replace(k + ".pryc", k)

    # opakovaný remastering: vychází z původní skladby, výsledek je stejný a záloha jen jedna
    h = song("Hotel", 495); raw[h] = open(h, "rb").read()
    remaster(w, [h], "flac"); fh = next(out.glob("*Hotel*")); first = pcm(fh)
    for _ in range(2):
        again(w, h)
        # liší se jen o náhodný šum při převodu na 16 bitů (dither)
        assert np.abs(pcm(fh).astype(int) - first).max() <= 3, "opakovaný remastering z původní skladby musí dát stejný výsledek"
    zal = lambda: sorted((TMP / "zalohy").glob("*/Hotel*"))
    assert [z.name for z in zal()] == ["Hotel.flac"] * 3, zal()      # každé spuštění má vlastní podsložku
    # remastering už remasterovaného souboru: vrátit jde pořád první původní skladba
    w.rm.files.clear(); w.rm.out.setText(str(TMP / "vystup2")); w.rm.add_paths([str(fh)]); again(w, str(fh))
    f2 = next((TMP / "vystup2").glob("*Hotel*"))
    assert np.array_equal(pcm(backup.original_of(backup.read_mark(str(f2)))), pcm(h))
    assert len(zal()) == 3

    # jiný formát výstupu: WAV -> MP3
    e = song("Echo", 770, ".wav"); raw[e] = open(e, "rb").read()
    before = remaster(w, [e], "mp3")
    w.rm.revert([e]); check(w, e, before)
    assert [f.suffix for f in out.glob("*Echo*") if f.suffix != ".kos"] == [".wav"]

    # výstup smazaný ručně: není co vracet, volba není dostupná
    g = song("Golf", 880); raw[g] = open(g, "rb").read()
    remaster(w, [g], "flac")
    os.remove(next(out.glob("*Golf*")))
    assert not w.rm._remastered_files(g)
    assert not warned, warned
    assert backup.usage(str(TMP / "zalohy"))[0] > 5
    backup.delete_backups(str(TMP / "zalohy"))
    assert backup.usage(str(TMP / "zalohy")) == (0, 0) and not [x for x in (TMP / "zalohy").iterdir() if x.is_dir()]
    for p, data in raw.items():
        assert open(p, "rb").read() == data, f"původní soubor {p} se nesmí změnit"
    w._quitting = True; w.close()
    print("Vrácení do původní podoby: v pořádku")


if __name__ == "__main__":
    main()
    sys.stdout.flush()
