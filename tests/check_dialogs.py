# SPDX-License-Identifier: GPL-3.0-or-later
"""Zkouška dialogů: žádný text se v okně s hlášením neuřízne – ve všech jazycích a při různé velikosti písma.

Spuštění: python tests/check_dialogs.py
"""
import ast
import os
import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
TMP = tempfile.mkdtemp(prefix="remaster-dialogs-")
# běžná obrazovka 1920×1080: na malé (výchozí 800×800) Qt počítá šířku dialogů jinak a chyba se neprojeví
pathlib.Path(TMP, "obrazovka.json").write_text(
    '{"screens": [{"name": "test", "x": 0, "y": 0, "width": 1920, "height": 1080, '
    '"logicalDpi": 96, "logicalBaseDpi": 96, "dpr": 1}]}', encoding="utf-8")
os.chdir(TMP)                       # cesta s dvojtečkou (C:) by v nastavení Qt nešla zapsat
os.environ["QT_QPA_PLATFORM"] = "offscreen:configfile=obrazovka.json"
os.environ["LOCALAPPDATA"] = TMP
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QEvent  # noqa: E402
from PySide6.QtGui import QFont  # noqa: E402
from PySide6.QtWidgets import QApplication, QLabel, QMessageBox  # noqa: E402

import app  # noqa: E402
from core import i18n  # noqa: E402


def texts():
    """Delší texty rozhraní – kterýkoli z nich se může objevit v okně s hlášením."""
    out = set()
    for f in ("app.py", "settings_dialog.py", "update_dialog.py", "report_dialog.py"):
        for n in ast.walk(ast.parse((ROOT / f).read_text(encoding="utf-8"))):
            if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "tr" and n.args \
                    and isinstance(n.args[0], ast.Constant) and len(n.args[0].value) > 35:
                out.add(n.args[0].value)
    return sorted(out)


def cut(box):
    """Popis uříznutého textu, nebo None."""
    for name in ("qt_msgbox_label", "qt_msgbox_informativelabel"):
        lb = box.findChild(QLabel, name)
        if lb is None or not lb.isVisible():
            continue
        g = lb.geometry()
        need = lb.heightForWidth(g.width()) if lb.wordWrap() else lb.sizeHint().height()
        if need > g.height() or g.right() > box.width() or g.bottom() > box.height() \
                or (not lb.wordWrap() and lb.sizeHint().width() > g.width()):
            return f"{name}: potřebuje {need}, má {g.width()}×{g.height()}, zalamování {lb.wordWrap()}"
    return None


def main():
    q = QApplication(sys.argv)
    app._DialogText.apply()
    assert q.primaryScreen().size().width() == 1920, q.primaryScreen().size()
    langs = sys.argv[1:] or ["cs", "en", "sk", "de", "pl"]
    joined = "{n} z přidaných skladeb už byly remasterované.", \
        "Jsou v seznamu označené ikonou ↺. Do původní podoby je vrátíte pravým tlačítkem myši → Vrátit do původní podoby."
    bad, n = [], 0
    base = [t for t in texts() if len(t) > 60]      # kratší se vejdou na řádek vždy
    for lang in langs:
        i18n.set_lang(lang)
        for size in (9, 11) if lang == "cs" else (9,):
            f = QFont(q.font()); f.setPointSizeF(size); q.setFont(f)
            for t in ["\n".join(i18n.tr(x) for x in joined)] + [i18n.tr(x) for x in base]:
                for main_text, info in ((t, ""), ("Remastering", t)) if lang == "cs" else ((t, ""),):
                    b = QMessageBox(QMessageBox.Information, "Re-Master", main_text, QMessageBox.Ok)
                    b.setInformativeText(info); b.show(); q.processEvents(); q.processEvents()
                    # Windows si o nové rozložení řekne ještě po zobrazení
                    q.postEvent(b, QEvent(QEvent.LayoutRequest)); q.processEvents(); q.processEvents()
                    c = cut(b); n += 1
                    if c:
                        bad.append(f"{lang}/{size}: {t[:70]!r} – {c}")
                    b.close(); b.deleteLater()
    print("\n".join(bad[:20]))
    print(f"Dialogy: {n} zkoušek, uříznutých {len(bad)}")
    sys.stdout.flush()
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
