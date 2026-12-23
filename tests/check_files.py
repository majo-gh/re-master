# SPDX-License-Identifier: GPL-3.0-or-later
"""Zkouška: práce se soubory při remasteringu a v Tagách – nic cizího se nepřepíše, upravené tagy zůstanou,
stejná skladba se pozná i v jiné podobě a smazat jdou jen vybrané tagy.

Spuštění: python tests/check_files.py
"""
import os
import pathlib
import shutil
import sys
import traceback

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from check_revert import TMP, app, backup, level, pcm, qapp, row, song, wait  # noqa: E402
from PySide6.QtWidgets import QMessageBox, QTableWidgetItem  # noqa: E402
from shiboken6 import Shiboken  # noqa: E402

from core import tags  # noqa: E402

OUT = TMP / "vystup"
said = []
QMessageBox.information = staticmethod(lambda *a, **k: said.append(a[2]))


def go(w, paths, out=OUT, ref=None):
    """Seznam jen s danými skladbami a jejich remastering."""
    rm = w.rm
    rm.out.setText(str(out)); rm.match.setChecked(bool(ref)); rm.ref.setText(ref or ""); rm.bits.setCurrentIndex(0)
    rm.files.clear(); rm.add_paths(paths)
    wait(lambda: all(level(rm, p) not in ("", "…") for p in rm._rm_paths()))
    rm.run()
    wait(lambda: w.banner.busy["rm"]); wait(lambda: not w.banner.busy["rm"], 120)


def names(folder=OUT):
    return sorted(f.name for f in folder.glob("*") if f.is_file())


def set_tags(p, **new):
    tags.write(str(p), dict(tags.read(str(p)), **new), total=1, cover=None, remove_cover=False)


def test_output(w):
    """Výstup nepřepíše cizí soubor, zachová upravené tagy a pozná i přejmenovaný soubor."""
    a = song("Alfa", 440); fa = OUT / "Alfa.flac"
    go(w, [a]); set_tags(fa, title="Můj název")
    go(w, [a])
    assert tags.read(str(fa))["title"] == "Můj název", "upravený název se opakovaným remasteringem ztratil"
    new = OUT / "Jinak.flac"
    os.replace(fa, new); app.pairs_renamed({str(fa): str(new)})
    go(w, [a])
    assert names() == ["Jinak.flac"], names()

    other = TMP / "album2"; other.mkdir()
    x = song("Intro", 300); y = str(other / "Intro.flac"); shutil.copy(song("Tmp", 900), y)
    go(w, [x]); before = pcm(OUT / "Intro.flac")
    go(w, [y])
    assert (pcm(OUT / "Intro.flac") == before).all(), "výstup jiné skladby se přepsal"
    assert "Intro (2).flac" in names()
    go(w, [y])
    assert "Intro (3).flac" not in names(), "opakovaný remastering má nahradit vlastní výstup"

    own = OUT / "Vzacna.flac"; shutil.copy(song("Tmp2", 350), own); data = own.read_bytes()
    z = str(other / "Vzacna.flac"); shutil.copy(song("Tmp3", 980), z)
    go(w, [z])
    assert own.read_bytes() == data, "přepsal se soubor, který program nevytvořil"


def test_reference(w):
    """Reference z výstupní složky se během práce nezmění, i když se nahradí novou verzí."""
    import core.remaster as r
    out = TMP / "vystup-ref"; songs = [song(n, f) for n, f in (("R1", 400), ("R2", 500), ("R3", 600))]
    go(w, songs, out)
    seen, orig = [], r.remaster_file

    def spy(src, dst, reference=None, **k):
        seen.append(pathlib.Path(reference).read_bytes())
        return orig(src, dst, reference=None, **k)
    r.remaster_file = spy
    try:
        go(w, songs, out, ref=str(out / "R2.flac"))
    finally:
        r.remaster_file = orig
    assert len(seen) == 3 and len(set(seen)) == 1, "reference se během práce změnila"


def test_same_track(w):
    """Původní soubor, záloha a remasterovaná verze jsou jedna skladba; vychází se z původní."""
    rm = w.rm
    c = song("Gama", 660); go(w, [c]); fc = str(OUT / "Gama.flac")
    bk = str(next((TMP / "zalohy").rglob("Gama.flac")))
    first = pcm(fc).astype(int)
    rm.files.clear(); rm._user_add([fc, bk, c])
    assert rm._rm_paths() == [c], rm._rm_paths()
    assert len(rm.same) == 2 and said, "chybí zpráva o skladbách, které v seznamu už jsou"
    assert len(list((TMP / "zalohy").rglob("Gama*"))) == 1
    for p in (fc, bk):                              # opakovaně z remasterované verze i ze zálohy: zvuk se nemění
        go(w, [p])
        assert abs(pcm(fc).astype(int) - first).max() <= 3, "nevycházelo se z původní skladby"
        assert len(list((TMP / "zalohy").rglob("Gama*"))) == 1, "zálohuje se záloha nebo remasterovaná verze"

    out2 = TMP / "vystup2"; go(w, [c], out2)
    assert {f for f, _ in rm._remastered_files(c)} == {fc, str(out2 / "Gama.flac")}
    rm.revert([c])
    assert not rm._remastered_files(c), "vrátit se mají remasterované verze ve všech složkách"

    d = song("Delta", 610); go(w, [d]); os.remove(OUT / "Delta.flac")
    rm.files.clear(); rm.add_paths([d])
    assert rm.files.item(0).data(app.MARK) is None, "fajfka i bez remasterovaného souboru"


def test_lists(w):
    """Zmizelý soubor je označený, Ctrl+Z vrátí i fajfku, dotaz na smazání řekne, co se maže."""
    rm = w.rm
    a, b = song("Pryc", 700), song("Zustala", 720)
    go(w, [b])
    assert app.file_kinds([b]) and app.file_kinds([str(OUT / "Zustala.flac")]) != app.file_kinds([b])
    assert app.file_kinds([a]) == ""
    rm.files.selectRow(0); rm.remove(); rm.files._undo.undo()
    assert rm.files.item(0).data(app.MARK) == "done", "Ctrl+Z ztratil fajfku"

    foreign = [x for x in Shiboken.getAllValidWrappers() if isinstance(x, QTableWidgetItem) and not Shiboken.createdByPython(x)]
    assert not foreign, "položky seznamu vytvořené uvnitř Qt: po jejich smazání by program mohl spadnout"

    rm.add_paths([a]); wait(lambda: level(rm, a) not in ("", "…"))
    os.rename(a, a + ".jinde"); w.check_missing()
    assert rm.files.item(row(rm, a)).data(app.MISSING) is not None
    assert rm.files.item(row(rm, b)).data(app.MISSING) is None
    rm.run(); wait(lambda: w.banner.busy["rm"]); wait(lambda: not w.banner.busy["rm"], 120)
    assert "nepodařilo" in rm.status.text(), rm.status.text()
    os.rename(a + ".jinde", a); w.check_missing()
    assert rm.files.item(row(rm, a)).data(app.MISSING) is None


def test_sync(w):
    """Synchronizovat záložky: remasterovaná verze nahradí původní na Tagách i Vypalování."""
    rm = w.rm
    w.settings.setValue("flow/sync", "true")
    for t in (rm.files, w.tag.table, w.cd.table):
        t.setRowCount(0)
    m = song("Mike", 520); app.add_checked(rm, [m], rm._user_add, rm._rm_paths)
    wait(lambda: level(rm, m) not in ("", "…"))
    assert w.tag.paths() == [m] and app.list_paths(w.cd) == [m]
    rm.run(); wait(lambda: w.banner.busy["rm"]); wait(lambda: not w.banner.busy["rm"], 120)
    dst = str(OUT / "Mike.flac")
    assert w.tag.paths() == [dst] and app.list_paths(w.cd) == [dst], (w.tag.paths(), app.list_paths(w.cd))
    w.settings.setValue("flow/sync", "false")


def test_tags(w):
    """Smazat jde jen interpret alba; další uložení ho nevrátí a značka remasteringu zůstane."""
    t = w.tag; t.table.setRowCount(0)
    files = [str(TMP / "hudba" / n) for n in ("T1.flac", "T2.mp3")]
    shutil.copy(song("T0", 330), files[0]); go(w, [files[0]]); files[0] = str(OUT / "T1.flac")
    song("T2", 340, ".mp3")
    for p in files:
        set_tags(p, title="Píseň", artist="Zpěvák", album="Deska", albumartist="Různí", date="1999", genre="Pop", tracknumber=3)
    t.table.setRowCount(0); t.add_paths(files); qapp.processEvents()
    ask = app.ClearTagsDialog.ask
    try:
        app.ClearTagsDialog.ask = classmethod(lambda *a: ["albumartist"])
        t.clear_tags()
        for p in files:
            d = tags.read(p)
            assert not d["albumartist"] and (d["title"], d["artist"], d["album"], d["genre"]) == ("Píseň", "Zpěvák", "Deska", "Pop"), d
        assert backup.read_mark(files[0]), "zmizela značka remasteringu"
        for r in range(2):
            t.table.item(r, t.C_ALBUM).setText("Jiná deska")
        t.run(); wait(lambda: t.bsave.isEnabled())        # do souborů se během ukládání nesahá (ve Windows by to vadilo)
        assert all(tags.read(p)["album"] == "Jiná deska" for p in t.paths()), t.log.toPlainText()
        assert not any(tags.read(p)["albumartist"] for p in t.paths()), "smazaný interpret alba se uložením vrátil"
        app.ClearTagsDialog.ask = classmethod(lambda *a: list(tags.PARTS))
        t.clear_tags()
        assert not any(tags.read(p)[k] for p in t.paths() for k in ("artist", "album", "genre", "tracknumber"))
    finally:
        app.ClearTagsDialog.ask = ask
    d = app.ClearTagsDialog(w, 2, True)
    assert not d.bok.isEnabled()
    d.boxes["albumartist"].setChecked(True); assert d.bok.isEnabled() and not d.all.isChecked()
    d.all.click(); assert all(b.isChecked() for b in d.boxes.values())


def main():
    w = app.Main(); w.show(); w.watcher.stop_evt.set()
    for t in (test_output, test_reference, test_same_track, test_lists, test_sync, test_tags):
        try:
            t(w)
        except BaseException:
            traceback.print_exc(file=sys.stdout); sys.stdout.flush()
            os._exit(1)
        print("  ok  ", t.__doc__.split(";")[0].split("\n")[0], flush=True)
    w._quitting = True; w.close()
    print("Práce se soubory: v pořádku", flush=True)


if __name__ == "__main__":
    main()
